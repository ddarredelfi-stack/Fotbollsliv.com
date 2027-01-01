"""
The admin panel: log in, see what is going on, answer questions and control the automations. The teams are in
admin_teams.py and admin_clubs.py, and the rest of what visitors read is in admin_content.py.

The pages are made here on the server and work without JavaScript. An owner can do everything, an editor everything but
settings and people.
"""
import gzip
import hashlib
import re
import secrets
import time
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import List, Optional
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, StrictUndefined

import automation
import content
import google_numbers
import news
import notifications
import season_change
import social_queue
from accounts import check_login, create_user, make_session_id, new_password, start_session
from automation import JOBS, RETRIES, by_name, get_state, next_time, played
from config import ADMIN_SETUP_CODE, CRON_SECRET, ROOT_DIR, STOCKHOLM
from content import normalize_name
from database import find_db, log_change, now_utc
from questions import Question, about_tables, can_undo, find_questions, undo_answer
from swedish import (SHORT_WEEKDAYS, WEEKDAYS, capital, clock, county_name, date_of, day_of, decimal, in_words, listed,
                     local, number, thousands, weekday, when)

COOKIE = "admin_session"
MESSAGE_COOKIE = "admin_message"
SESSION_SECONDS = 14 * 24 * 3600
PASSWORD_MIN_LENGTH = 12  # Longer than for visitors, since these accounts can change the site
ROLES = {"owner": "Ägare", "editor": "Redaktör"}
SILENT = timedelta(hours=24)  # Then somebody has to look at a news source
STOPPED = timedelta(hours=1)  # Without a call from the schedule

HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; "
                               "connect-src 'self'; img-src 'self' data: https:; form-action 'self'; "
                               "frame-ancestors 'none'; base-uri 'none'",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex",
}

MENU = [  # Name, address and icon. Only owners see the last group in full.
    ("", [("Översikt", "/admin", "home"), ("Godkänn", "/admin/godkann", "check"), ("Google", "/admin/google", "search")]),
    ("Innehåll", [("Tabeller", "/admin/tabeller", "table"), ("Lag och tröjor", "/admin/lag", "shirt"),
                  ("Nyheter", "/admin/nyheter", "news"), ("Blogg", "/admin/blogg", "pen"),
                  ("Annonser", "/admin/annonser", "ad")]),
    ("Automatik", [("Automationer", "/admin/automationer", "bolt"), ("Inlägg", "/admin/inlagg", "send"),
                   ("Källor", "/admin/kallor", "chain")]),
    ("Styrning", [("Användare", "/admin/anvandare", "people"), ("Inställningar", "/admin/installningar", "settings"),
                  ("Ändringslogg", "/admin/logg", "log")]),
]
ONLY_FOR_OWNERS = {"Användare", "Inställningar"}
BOTTOM = [  # At the bottom of a phone: what it is called there, address, icon and name in the menu
    ("Hem", "/admin", "home", "Översikt"), ("Godkänn", "/admin/godkann", "check", "Godkänn"),
    ("Inlägg", "/admin/inlagg", "send", "Inlägg"), ("Automatik", "/admin/automationer", "bolt", "Automationer"),
    ("Mer", "/admin/mer", "more", "Mer"),
]


class PanelError(Exception):
    """Shows a page with this text instead of the one that was asked for"""

    def __init__(self, status_code: int, title: str, text: str):
        self.status_code, self.title, self.text = status_code, title, text


def only_from_the_panel(request: Request):
    """Another site must not be able to make the browser of somebody who is logged in send a form to us"""
    if request.method == "GET":
        return
    site = request.headers.get("sec-fetch-site")
    if not site:  # An older browser
        host = request.headers.get("x-forwarded-host") or request.headers.get("host")
        site = "same-origin" if urlsplit(request.headers.get("origin", "")).netloc == host else "unknown"
    if site != "same-origin":
        raise PanelError(403, "Det gick inte", "Formuläret skickades från en annan sida än panelen.")


router = APIRouter(prefix="/admin", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])


class PublicFiles(StaticFiles):
    """What the panel looks like, and the shirt that a browser draws, which the site has too. A CDN keeps the files until
    there is a new version of the server, and that has other addresses in the panel."""

    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "public, max-age=3600, s-maxage=31536000"
        return response


static_files = PublicFiles(directory=ROOT_DIR / "static")


# --- Swedish texts ---

SCHEDULES = {  # The choices in the panel
    "10": "Var tionde minut", "30": "Varje halvtimme", "60": "Varje timme", "180": "Var tredje timme",
    "360": "Var sjätte timme", "day": "Varje dag", **{f"day-{n}": f"Varje {day}" for n, day in enumerate(WEEKDAYS)},
}


def for_input(moment: Optional[datetime]) -> str:
    """The way a date field wants it"""
    return f"{moment.astimezone(STOCKHOLM):%Y-%m-%dT%H:%M}" if moment else ""


def from_input(text: str) -> Optional[datetime]:
    """None if nothing is chosen"""
    try:
        return datetime.fromisoformat(text).replace(tzinfo=STOCKHOLM)
    except ValueError:
        return None


def schedule_choice(schedule: dict) -> str:
    """Its key in SCHEDULES"""
    if "every" in schedule:
        return str(schedule["every"])
    return f"day-{schedule['weekday']}" if "weekday" in schedule else "day"


def schedules_for(job: automation.Job) -> dict:
    """The posts have times of their own, so that job has to run often"""
    return {key: SCHEDULES[key] for key in ("10", "30", "60")} if job.asks else SCHEDULES


def describe_schedule(schedule: dict) -> str:
    text = SCHEDULES.get(schedule_choice(schedule)) or f"Var {schedule['every']}:e minut"
    return f"{text} kl. {schedule['at'].replace(':', '.')}" if "at" in schedule else text


def describe_team(team: Optional[dict]) -> str:
    """The row of a team in short"""
    if team is None:
        return "–"
    deducted = f", {team['deducted']} poängs avdrag" if team.get("deducted") else ""
    return (f"{number(played(team), 'match', 'matcher')}, {team['wins']}-{team['draws']}-{team['losses']}, "
            f"{team['goals_for']}–{team['goals_against']}{deducted}")


templates = Environment(
    loader=FileSystemLoader(ROOT_DIR / "templates"), autoescape=True, undefined=StrictUndefined,
    trim_blocks=True, lstrip_blocks=True,
)
templates.filters.update(when=when, day=day_of, date=date_of, clock=clock, for_input=for_input, thousands=thousands,
                         decimal=decimal, schedule=describe_schedule, capital=capital, in_words=in_words,
                         county=county_name, urldecode=unquote)
# In the addresses of the files, so that the browser fetches them again when they have changed
version = hashlib.sha256(b"".join(path.read_bytes() for path in sorted((ROOT_DIR / "static").iterdir())))
templates.globals.update(number=number, in_words=in_words, ROLES=ROLES, VERSION=version.hexdigest()[:10],
                         season_now=content.default_season)


def render(template: str, status_code: int = 200, **context) -> HTMLResponse:
    html = templates.get_template(template).render(status_code=status_code, **context)
    return HTMLResponse(html, status_code, HEADERS)


# --- What somebody has to do ---

@dataclass
class Todo:
    """A line that disappears when it is done. The menu, the start page and the button on top all come from these."""
    title: str
    area: str  # A name in the menu
    url: str
    text: str = ""  # The rest is for the start page
    button: str = "Titta"
    button_url: str = ""
    shirt: Optional[str] = None  # The picture
    question: Optional[Question] = None  # That can be answered at once
    count: int = 1  # In the menu


def find_season_todos(fetches: bool) -> List[Todo]:
    """What the change of seasons waits for. "fetches" is if the results come by themselves."""
    area, url, latest = "Tabeller", "/admin/tabeller", max(content.current.started)
    todos, coming = [], latest + 1 if content.current.is_over(latest) else latest
    if season_change.held_back():
        todos.append(Todo(f"Sajten visar {content.default_season()}, fast {latest} har börjat", area, url,
                          "Visa den nya säsongen när siffrorna stämmer."))
    if fetches and season_change.is_late_to_begin(coming):
        todos.append(Todo(f"Inget resultat från {coming} har kommit", area, url,
                          f"Säsongen skulle börja {date_of(season_change.first_day(coming).isoformat())}. "
                          "Kontrollera källan och datumen."))
    if season_change.is_late_to_end(latest):
        todos.append(Todo(f"Matcher saknas i tabellen för {latest}", area, url,
                          f"Den sista omgången var {date_of(season_change.last_day(latest).isoformat())}. "
                          "Skriv in resultaten, eller lås säsongen som den är."))
    for season, results in sorted(content.current.results.items()):
        if results.get("is_locked") is False:
            todos.append(Todo(f"Säsongen {season} är inte låst", area, f"{url}/{season}",
                              "Lås den när tabellen stämmer. Till dess kan nya vikter ändra den."))
    first = season_change.first_day(coming) or date(coming, 4, 1)
    if season_change.today() >= first - season_change.SOON and (unknown := season_change.without_date(coming)):
        todos.append(Todo(f"Datum saknas för {unknown}", area, f"{url}/{coming}/datum",
                          "Sajten skriver ut när serien börjar för lagen som väntar på sitt nummer.", "Skriv in datum"))
    return todos


def find_stop(settings: dict) -> List[Todo]:
    """Why nothing happens by itself, if that is so"""
    area, url = "Automationer", "/admin/automationer"
    if settings.get("paused"):
        return [Todo("Nödstoppet är på", area, url)]
    if not CRON_SECRET:
        return [Todo("Automatiken är inte påslagen", area, url,
                     "CRON_SECRET saknas på servern. Be Claude lägga in den.")]
    if "last_tick_at" not in settings:
        return [Todo("Automatiken har inte startat än", area, url,
                     "Den brukar komma igång inom tio minuter. Gör den inte det, be Claude titta på schemat hos Vercel.")]
    if now_utc() - settings["last_tick_at"] > STOPPED:
        return [Todo("Automatiken har stannat", area, url,
                     f"Den hördes av senast {when(settings['last_tick_at'])}. Be Claude titta på schemat hos Vercel.")]
    return []


async def find_google_todos(db, state: dict) -> List[Todo]:
    """Until it is connected, if it stops working, and when pages of ours are not there any more"""
    todos, area, url = [], "Google", "/admin/google/koppla"
    if state["on"] and not google_numbers.is_connected(state):
        stopped = [problem["text"] for part, problem in state.get("closed", {}).items()
                   if google_numbers.has_worked(state, part)]
        if stopped:
            todos.append(Todo("Google släpper inte in panelen", area, url, " ".join(stopped), "Till kopplingen"))
        else:
            todos.append(Todo("Google är inte kopplat än", area, url, "Då ser du vad folk söker på, hur sajten används "
                              "och vilka sidor som finns i Google.", "Koppla"))
    ids, used = state.get("measuring_ids"), content.current.measuring["google"]
    if ids and used not in ids:
        todos.append(Todo("Besöken räknas på fel ställe i Analytics", area, url,
                          f"Sajten har {used or 'inget mät-id'}, men egendomen i panelen har {listed(ids)}."))
    if gone := [google_numbers.about_page(page["_id"]) for page in await google_numbers.find_gone(db)]:
        todos.append(Todo(
            f"{capital(in_words(len(gone)))} {'sida' if len(gone) == 1 else 'sidor'} har försvunnit ur Google", area,
            "/admin/google/sidor#saknas", f"{listed([page['name'] for page in gone], 5)} fanns där tidigare.",
            shirt=gone[0]["shirt"],
        ))
    return todos


async def find_todos(db) -> List[Todo]:
    settings, now = content.current.settings, now_utc()
    todos = find_stop(settings)
    for question in await find_questions(db):
        todos.append(Todo(question.todo, "Godkänn", question.url, shirt=question.shirt, question=question))

    states = {job.key: await get_state(db, job) for job in JOBS.values()}
    for key, state in states.items():
        if state["on"] and state["failures"] > RETRIES:
            todos.append(Todo(f"{JOBS[key].name} fungerar inte", "Automationer", f"/admin/automationer/{key}",
                              f"Sedan {when(state['failing_since'])}. {state['last_run']['summary']}"))

    if states["tabeller"]["on"] and automation.lacks_source():
        todos.append(Todo(f"Resultaten för {automation.season_to_fetch()} saknar källa", "Källor", "/admin/kallor",
                          f"Tabellen för {content.default_season()} visas så länge. Säg till Claude vilken källa du väljer."))
    todos += find_season_todos(states["tabeller"]["on"] and not automation.lacks_source())

    phones = await db["push_tokens"].estimated_document_count()
    if phones >= 0.9 * notifications.MAX_PHONES:
        todos.append(Todo(
            f"{thousands(phones)} av {thousands(notifications.MAX_PHONES)} telefoner är anmälda till notiser",
            "Automationer", "/admin/automationer/notiser",
            "När det är fullt kan ingen ny telefon anmälas. Säg till Claude om gränsen ska höjas.",
        ))

    sources = {source["name"] for source in news.get_sources() if source["on"]}
    for source in states["nyheter"]["sources"]:
        if source["name"] in sources and source["silent_since"] and now - source["silent_since"] > SILENT:
            todos.append(Todo(f"{source['name']} har inte svarat sedan {when(source['silent_since'])}", "Nyheter",
                              "/admin/nyheter", "Kontrollera adressen till flödet, eller stäng av källan."))

    todos += await find_google_todos(db, states["google"])

    places = social_queue.list_accounts(states["inlagg"])
    problems = {place["name"]: place["account"]["problem"] for place in places if place["account"]}
    for name, problem in {"Buffer": social_queue.problem_with_buffer(states["inlagg"]), **problems}.items():
        if problem:
            todos.append(Todo(f"{name} fungerar inte", "Källor", "/admin/kallor#konton", problem))
    if new := [place["name"] for place in places if place["choices"] and not place["is_chosen"]]:
        todos.append(Todo(f"Välj konto för {listed(new)}", "Källor", "/admin/kallor#konton",
                          "Buffer är kopplat. Säg vilka konton inläggen ska skickas till."))

    for what, which, teams in (("färger", "farger", teams_without_colors()), ("län", "lan", teams_without_county())):
        if teams:
            todos.append(Todo(
                f"{capital(in_words(len(teams), 'ett'))} lag saknar {what}", "Lag och tröjor",
                f"/admin/lag?visa={which}", f"{listed([team['team_name'] for team in teams], 5)}.", f"Välj {what}",
                f"/admin/lag/{teams[0]['team_id']}", teams[0]["shirt"], count=len(teams),
            ))
    return todos


def latest_teams() -> List[dict]:
    """In the latest table, also if the season has not started"""
    return content.get_entries("teams", max(content.current.seasons))


def teams_without_colors() -> List[dict]:
    return [team for team in latest_teams() if "shirt" not in content.current.facts.get(team["team_id"], {})]


def teams_without_county() -> List[dict]:
    return [team for team in latest_teams() if not team["county"]]


# --- Who is using the panel ---

def go_to(path: str, message: str = "") -> RedirectResponse:
    """Show another page after a change, with a message"""
    response = RedirectResponse(path, 303, HEADERS)
    if message:
        response.set_cookie(MESSAGE_COOKIE, quote(message), 60, path="/admin", httponly=True, samesite="lax")
    return response


@dataclass
class Panel:
    request: Request
    db: object
    user: dict

    @property
    def is_owner(self) -> bool:
        return self.user["role"] == "owner"

    async def page(self, template: str, area: str, title: str = "", status_code: int = 200, *,
                   back: Optional[tuple[str, str]] = None, todos: Optional[List[Todo]] = None, **context) -> HTMLResponse:
        """"area" is the name in the menu, and "back" the name and the address of the page above this one"""
        todos = await find_todos(self.db) if todos is None else todos
        counts = Counter()
        for todo in todos:
            counts[todo.area] += todo.count
        message = self.request.cookies.get(MESSAGE_COOKIE)
        response = render(
            template, status_code, area=area, title=title or area, back=back, user=self.user, is_owner=self.is_owner,
            todos=todos, counts=counts, menu=self.menu(), bottom=BOTTOM, message=unquote(message or ""),
            paused=content.current.settings.get("paused", False), **context,
        )
        if message:
            response.delete_cookie(MESSAGE_COOKIE, path="/admin")
        return response

    def menu(self) -> List[tuple]:
        return [(heading, [item for item in items if self.is_owner or item[0] not in ONLY_FOR_OWNERS])
                for heading, items in MENU]

    def go(self, path: str, message: str = "") -> RedirectResponse:
        return go_to(path, message)

    async def log(self, text: str):
        await log_change(self.db, self.user["name"], text)


async def get_database(db=Depends(find_db)):
    if db is None:
        raise PanelError(503, "Panelen väntar på databasen", "Sajten fungerar, men panelen behöver en databas för att "
                         "spara det du ändrar. Den är gratis och slås på i Vercel. Be Claude om stegen.")
    return db


async def get_panel(request: Request, db=Depends(get_database)) -> Panel:
    token = request.cookies.get(COOKIE)
    session = token and await db["sessions"].find_one({"_id": make_session_id(token), "admin": True})
    user = session and session["expires_at"] > time.time() and await db["users"].find_one({"_id": session["email"]})
    if not user or user.get("role") not in ROLES:
        raise HTTPException(303, headers={"Location": "/admin/logga-in", **HEADERS})
    await content.refresh(db)
    return Panel(request, db, user)


async def get_owner(panel: Panel = Depends(get_panel)) -> Panel:
    if not panel.is_owner:
        raise PanelError(403, "Bara för ägare", "Den här sidan kan bara ägaren öppna.")
    return panel


async def let_in(request: Request, db, user: dict, path: str = "/admin", message: str = "") -> RedirectResponse:
    token = await start_session(db, user, SESSION_SECONDS, admin=True)
    response = go_to(path, message)
    secure = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(COOKIE, token, SESSION_SECONDS, path="/admin", secure=secure, httponly=True, samesite="lax")
    return response


@router.get("/logga-in")
async def login_page(_=Depends(get_database)):
    return render("login.html", email="", error="")


@router.post("/logga-in")
async def login(request: Request, email: str = Form("", max_length=254), password: str = Form("", max_length=200),
                db=Depends(get_database)):
    try:
        user = await check_login(db, email, password)
        if user.get("role") not in ROLES:
            raise HTTPException(403, "Kontot har inte tillgång till panelen")
    except HTTPException as e:
        return render("login.html", e.status_code, email=email, error=e.detail)
    return await let_in(request, db, user)


@router.post("/logga-ut")
async def logout(request: Request, db=Depends(get_database)):
    await db["sessions"].delete_one({"_id": make_session_id(request.cookies.get(COOKIE, ""))})
    response = RedirectResponse("/admin/logga-in", 303, HEADERS)
    response.delete_cookie(COOKIE, path="/admin")
    return response


async def set_panel_user(db, name: str, email: str, password: str, role: str) -> dict:
    """
    Create an account for the panel, or give an existing one a new password and a role. The old password never gets
    anybody in, since anyone can register an account in the app with an address that is not theirs.
    """
    if len(password) < PASSWORD_MIN_LENGTH:
        raise HTTPException(400, f"Lösenordet måste ha minst {PASSWORD_MIN_LENGTH} tecken")
    email = normalize_name(email.strip())
    user = await db["users"].find_one({"_id": email})
    if user is None:
        return await create_user(db, name, email, password, role=role)
    fields = {**await new_password(password), "role": role, "failed_logins": [], "name": name.strip() or user["name"]}
    await db["users"].update_one({"_id": email}, {"$set": fields})
    await db["sessions"].delete_many({"email": email})
    return {**user, **fields}


@router.get("/start")
async def start_page(_=Depends(get_database)):
    return render("start.html", name="", email="", error="", min_length=PASSWORD_MIN_LENGTH)


@router.post("/start")
async def create_owner(request: Request, code: str = Form("", max_length=200), name: str = Form("", max_length=100),
                       email: str = Form("", max_length=254), password: str = Form("", max_length=200),
                       db=Depends(get_database)):
    """
    For the first owner, and for one who has forgotten the password. The code is an environment variable on the server
    and works once.
    """
    settings, setup_code = db["settings"], ADMIN_SETUP_CODE or ""
    used = hashlib.sha256(setup_code.encode()).hexdigest()
    try:
        if len(setup_code) < 16 or not secrets.compare_digest(code.strip().encode(), setup_code.encode()):
            raise HTTPException(403, "Startkoden stämmer inte")
        await settings.update_one({"_id": "site"}, {"$setOnInsert": {"last_tick_at": now_utc()}}, upsert=True)
        unused = {"_id": "site", "used_setup_codes": {"$ne": used}}
        if not (await settings.update_one(unused, {"$push": {"used_setup_codes": used}})).modified_count:
            raise HTTPException(403, "Startkoden är redan använd")
        try:
            user = await set_panel_user(db, name, email, password, "owner")
        except HTTPException:
            await settings.update_one({"_id": "site"}, {"$pull": {"used_setup_codes": used}})
            raise
    except HTTPException as e:
        return render("start.html", e.status_code, name=name, email=email, error=e.detail,
                      min_length=PASSWORD_MIN_LENGTH)
    await log_change(db, user["name"], "Ett konto för ägaren är skapat med startkoden")
    return await let_in(request, db, user)


# --- The start page ---

def what_is_missing(job: automation.Job, state: dict) -> str:
    """Why an automation has nothing to do, if that is so"""
    if job.key == "tabeller" and automation.lacks_source():
        return "Saknar källa"
    return "Inte kopplad än" if job.key == "google" and not google_numbers.is_connected(state) else ""


def job_status(job: automation.Job, state: dict) -> tuple[str, str, str]:
    """A text, the colour of it and an icon"""
    last = state["last_run"]
    if (state.get("running_until") or now_utc()) > now_utc():
        return "Kör nu", "", "clock"
    if not state["on"]:
        return "Avstängd", "", "pause"
    if content.current.settings.get("paused"):
        return "Stoppad", "danger", "pause"
    if state["failures"] > RETRIES:
        return "Fungerar inte", "danger", "warning"
    if state["failures"]:
        return "Försöker igen", "warn", "clock"
    if missing := what_is_missing(job, state):
        return missing, "warn", "clock"
    if not last:
        return "Inte körd än", "", "clock"
    if last["status"] == "waiting":
        return "Väntar på ditt ja", "warn", "clock"
    return f"Klart {when(last['started_at'])}", "ok", "check"


async def job_rows(db) -> List[dict]:
    rows = []
    for job in JOBS.values():
        state = await get_state(db, job)
        is_going = state["on"] and not content.current.settings.get("paused")
        next_time = f"Nästa gång {when(state['next_run_at'])}" if state["next_run_at"] else "Körs snart"
        rows.append({"job": job, "state": state, "status": job_status(job, state),
                     "next": next_time if is_going else "Går inte nu"})
    return rows


def how_it_runs(jobs: List[dict], stop: List[Todo]) -> str:
    if stop:
        return "Automatiken är stoppad." if content.current.settings.get("paused") else f"{stop[0].title}."
    going = [row for row in jobs
             if row["state"]["on"] and row["state"]["failures"] <= RETRIES and not what_is_missing(row["job"], row["state"])]
    if len(going) == len(jobs):
        return f"Alla {in_words(len(jobs))} automationer går."
    return f"{capital(in_words(len(going), 'en'))} av {in_words(len(jobs))} automationer går."


async def posts_this_week(db) -> List[dict]:
    """The days from Monday to Sunday, with what is sent to Instagram and X"""
    today, state = local(now_utc()).replace(hour=0, minute=0, second=0, microsecond=0), await get_state(db, JOBS["inlagg"])
    days = [today + timedelta(days=n - today.weekday()) for n in range(7)]
    items = await social_queue.find_items(db, {"send_at": {"$gte": days[0], "$lt": days[0] + timedelta(days=7)}})
    posts = {day.date(): [] for day in days}
    for item in items:
        text, *look = social_queue.status_of(item, state)
        status = (f"Kl. {clock(item.saved['send_at'])}", "", "clock") if text == "Planerat" else (text, *look)
        posts[local(item.saved["send_at"]).date()].append((item, status))
    return [{"date": day, "name": SHORT_WEEKDAYS[day.weekday()], "posts": posts[day.date()], "is_over": day < today}
            for day in days]


@router.get("")
async def overview(panel: Panel = Depends(get_panel)):
    season, day_ago = content.default_season(), now_utc() - timedelta(days=1)
    teams, jobs = content.get_entries("teams", season), await job_rows(panel.db)
    todos = await find_todos(panel.db)
    paused = content.current.settings.get("paused", False)
    waiting = todos[1:] if paused else todos  # The stop has a box of its own on the page
    accounts = await panel.db["users"].count_documents({"role": {"$exists": False}})
    phones = await panel.db["push_tokens"].count_documents({})
    return await panel.page(
        "overview.html", "Översikt", weekday(now_utc()), todos=todos, waiting=waiting, jobs=jobs,
        week=local(now_utc()).isocalendar().week, running=how_it_runs(jobs, find_stop(content.current.settings)),
        heading=f"{capital(in_words(len(waiting)))} {'sak' if len(waiting) == 1 else 'saker'} väntar på dig" if waiting
        else "Inget väntar på dig",
        days=await posts_this_week(panel.db),
        figures=[
            ("lag i tabellen", len(teams)),
            (f"matcher {season}", sum(team["matches_played"] for team in teams) // 2),
            (f"mål {season}", sum(team["goals_for"] for team in teams)),
            ("nyheter det senaste dygnet", await panel.db["news"].count_documents({"found_at": {"$gt": day_ago}})),
            *[(name, count) for name, count in (("besökare med konto", accounts), ("telefoner med notiser", phones))
              if count],
        ],
        google=await google_numbers.figures_for_overview(panel.db),
        changes=await panel.db["changes"].find({}).sort("at", -1).limit(6).to_list(),
    )


@router.get("/mer")
async def more(panel: Panel = Depends(get_panel)):
    """The rest of the menu, for a phone"""
    in_bottom = {where for *_, where in BOTTOM}
    rest = [item for _, items in panel.menu() for item in items if item[0] not in in_bottom]
    return await panel.page("more.html", "Mer", rest=[*rest, ("Ditt konto", "/admin/konto", "person")])


# --- Questions ---

@router.get("/godkann")
async def approvals(visa: str = "", panel: Panel = Depends(get_panel)):
    answered = {"decided_at": {"$exists": True}, "is_undone": {"$exists": False}}
    answers = await panel.db["approvals"].find(answered, {"results": 0}).sort("decided_at", -1).limit(100).to_list()
    return await panel.page("approvals.html", "Godkänn", done=visa == "klara", questions=await find_questions(panel.db),
                            number_done=await panel.db["approvals"].count_documents(answered),
                            answers=[{**answer, "can_undo": can_undo(answer)} for answer in answers])


@router.post("/godkann")
async def answer_question(key: str = Form(), answer: str = Form(), back: str = Form(""),
                          panel: Panel = Depends(get_panel)):
    question = next((each for each in await find_questions(panel.db) if each.key == key and each.answer), None)
    done = question and await question.answer(panel.db, answer == "yes", panel.user["name"])
    return panel.go("/admin" if back == "/admin" else "/admin/godkann",
                    done or "Frågan är redan besvarad, eller ersatt av en nyare.")


@router.post("/godkann/angra")
async def take_back(approval_id: str = Form(), panel: Panel = Depends(get_panel)):
    """What somebody has said about a team"""
    done = await undo_answer(panel.db, approval_id, panel.user["name"])
    return panel.go("/admin/godkann?visa=klara", done or "Det går inte att ångra längre. Ändra på lagets sida i stället.")


def compare(old: Optional[dict], new: dict) -> List[dict]:
    """The teams that differ, the strange ones first"""
    before, after = by_name(old), by_name(new)
    rows = [{"name": name, "series": content.series_name(after.get(name) or before[name]),
             "before": describe_team(before.get(name)), "after": describe_team(after.get(name))}
            for name in before | after]
    return sorted((row for row in rows if row["before"] != row["after"]), key=lambda row: "–" not in row.values())


@router.get("/godkann/{approval_id}")
async def approval(approval_id: str, panel: Panel = Depends(get_panel)):
    found = await panel.db["approvals"].find_one({"_id": approval_id, "results": {"$exists": True}})
    if not found:
        return panel.go("/admin/godkann", "Frågan finns inte längre. Tabellerna har ändrats sedan dess.")
    new, old = found["results"], content.current.results.get(found["season"])
    question = about_tables(found) if found["status"] == "waiting" else None
    if question:
        question.links = question.links[1:]  # The first one leads here
    before = {(p["player_name"], p["team_name"]): p["goals"] for p in (old or {"scorers": []})["scorers"]}
    after = {(p["player_name"], p["team_name"]): p["goals"] for p in new["scorers"]}
    return await panel.page(
        "approval.html", "Godkänn", f"Stämmer de nya tabellerna för {found['season']}?",
        back=("Godkänn", "/admin/godkann"), approval=found,
        question=question, teams=compare(old, new),
        players=[{"name": key[0], "team": key[1], "before": before.get(key, "–"), "after": after.get(key, "–")}
                 for key in before | after if before.get(key) != after.get(key)],
    )


# --- Automations ---

def find_job(key: str) -> automation.Job:
    if key not in JOBS:
        raise PanelError(404, "Sidan finns inte", "Det finns ingen automation med det namnet.")
    return JOBS[key]


def is_on(state: str) -> bool:
    """The end of the address of a switch"""
    if state not in ("pa", "av"):
        raise PanelError(404, "Sidan finns inte", "Kontrollera adressen, eller gå till översikten.")
    return state == "pa"


@router.get("/automationer")
async def automations(panel: Panel = Depends(get_panel)):
    return await panel.page(
        "automations.html", "Automationer", jobs=await job_rows(panel.db), names=JOBS,
        runs=await panel.db["runs"].find({}).sort("started_at", -1).limit(15).to_list(),
    )


@router.get("/automationer/{key}")
async def automation_page(key: str, panel: Panel = Depends(get_panel)):
    job = find_job(key)
    state = await get_state(panel.db, job)
    return await panel.page(
        "automation.html", "Automationer", job.name, back=("Automationer", "/admin/automationer"), job=job, state=state,
        status_now=job_status(job, state), schedules=schedules_for(job), choice_now=schedule_choice(state["schedule"]),
        stuck=state["failures"] > RETRIES,
        runs=await panel.db["runs"].find({"job": key}).sort("started_at", -1).limit(20).to_list(),
    )


@router.post("/automationer/{key}")
async def save_automation(key: str, on: bool = Form(False), wait_for_yes: bool = Form(False), often: str = Form(),
                          at: str = Form(""), panel: Panel = Depends(get_panel)):
    job = find_job(key)
    if often not in schedules_for(job):
        raise PanelError(400, "Det gick inte", "Välj hur ofta automationen ska köras.")
    schedule = {"every": int(often)} if often.isdigit() else {"at": at}
    if often.startswith("day-"):
        schedule["weekday"] = int(often[-1])
    if "at" in schedule and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        return panel.go(f"/admin/automationer/{key}", "Fyll i ett klockslag, till exempel 05:30.")
    ask = wait_for_yes and job.can_ask
    fields = {"on": on, "ask": ask, "schedule": schedule, "next_run_at": next_time(schedule, now_utc())}
    await panel.db["automations"].update_one({"_id": key}, {"$set": fields}, upsert=True)
    text = describe_schedule(schedule)
    await panel.log(f"{job.name} är {'på' if on else 'av'}, {text[0].lower()}{text[1:]}" + (", frågar alltid först" if ask else ""))
    return panel.go(f"/admin/automationer/{key}", "Sparat.")


@router.post("/automationer/{key}/kor")
async def run_now(key: str, back: str = Form(""), panel: Panel = Depends(get_panel)):
    run = await automation.run_job(panel.db, find_job(key), panel.user["name"])
    return panel.go("/admin/tabeller" if back == "/admin/tabeller" else f"/admin/automationer/{key}",
                    run["summary"] if run else "Den kör redan. Titta igen om en stund.")


@router.post("/automationer/{key}/{state}")
async def switch_automation(key: str, state: str, panel: Panel = Depends(get_panel)):
    job, on = find_job(key), is_on(state)
    fields = {"on": on}
    if on:
        fields["next_run_at"] = next_time((await get_state(panel.db, job))["schedule"], now_utc())
    await panel.db["automations"].update_one({"_id": key}, {"$set": fields}, upsert=True)
    what = f"{job.name} är {'på' if on else 'av'}"
    await panel.log(what)
    return panel.go("/admin/automationer", f"{what}.")


@router.post("/nodstopp")
async def emergency_stop(stop: bool = Form(), panel: Panel = Depends(get_panel)):
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": {"paused": stop}}, upsert=True)
    await panel.log("Nödstoppet är på" if stop else "Nödstoppet är av")
    return panel.go("/admin/automationer", "Allt är stoppat. Sajten visar det som redan är publicerat." if stop
                    else "Automatiken är igång igen.")


# --- People ---

LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # Without those that look like each other


def make_password() -> str:
    """"k7mf-p3xw-9ahr-tq2d" """
    return "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(4))


async def people_page(panel: Panel, q: str = "", made: Optional[dict] = None) -> HTMLResponse:
    """"made" is a new password and who it is for. It is only shown here and now."""
    fields = {"name": 1, "role": 1, "created_at": 1}
    query = {"_id": {"$regex": re.escape(normalize_name(q.strip()))}, "role": {"$exists": False}}
    return await panel.page(
        "people.html", "Användare", q=q, made=made,
        team=await panel.db["users"].find({"role": {"$in": list(ROLES)}}, fields).sort("name", 1).to_list(),
        found=await panel.db["users"].find(query, fields).sort("_id", 1).limit(20).to_list() if q.strip() else [],
        accounts=await panel.db["users"].count_documents({"role": {"$exists": False}}),
    )


@router.get("/anvandare")
async def people(q: str = "", panel: Panel = Depends(get_owner)):
    return await people_page(panel, q)


@router.post("/anvandare")
async def add_person(name: str = Form("", max_length=100), email: str = Form("", max_length=254), role: str = Form(),
                     panel: Panel = Depends(get_owner)):
    """Also for somebody who is there already, and gets another role"""
    password = make_password()
    try:
        if role not in ROLES:
            raise HTTPException(400, "Välj en roll")
        if normalize_name(email.strip()) == panel.user["_id"]:
            raise HTTPException(400, "Ditt eget lösenord byter du under Ditt konto")
        user = await set_panel_user(panel.db, name, email, password, role)
    except HTTPException as e:
        return panel.go("/admin/anvandare", f"{e.detail}.")
    await panel.log(f"{user['name']} har tillgång till panelen som {ROLES[role].lower()}")
    return await people_page(panel, made={"name": user["name"], "email": user["_id"], "password": password})


@router.post("/anvandare/losenord")
async def give_new_password(email: str = Form(), panel: Panel = Depends(get_owner)):
    user = await panel.db["users"].find_one({"_id": email, "role": {"$in": list(ROLES)}})
    if not user or email == panel.user["_id"]:
        return panel.go("/admin/anvandare", "Ditt eget lösenord byter du under Ditt konto." if user
                        else "Personen har inte längre tillgång till panelen.")
    password = make_password()
    await set_panel_user(panel.db, user["name"], email, password, user["role"])
    await panel.log(f"{user['name']} har fått ett nytt lösenord till panelen")
    return await people_page(panel, made={"name": user["name"], "email": email, "password": password})


@router.post("/anvandare/ta-bort")
async def remove_person(email: str = Form(), account: bool = Form(False), panel: Panel = Depends(get_owner)):
    """Take away the access to the panel, or the whole account"""
    if email == panel.user["_id"]:
        return panel.go("/admin/anvandare", "Du kan inte ta bort dig själv.")
    user = await panel.db["users"].find_one({"_id": email})
    if not user:
        return panel.go("/admin/anvandare", "Kontot finns inte längre.")
    if account:
        await panel.db["users"].delete_one({"_id": email})
        await panel.log("Ett konto är borttaget")
    else:
        await panel.db["users"].update_one({"_id": email}, {"$unset": {"role": ""}})
        await panel.log(f"{user['name']} har inte längre tillgång till panelen")
    await panel.db["sessions"].delete_many({"email": email})
    return panel.go("/admin/anvandare", f"Kontot {email} är borttaget." if account
                    else f"{user['name']} har inte längre tillgång till panelen.")


# --- Your own account ---

@router.get("/konto")
async def account_page(panel: Panel = Depends(get_panel)):
    return await panel.page("account.html", "Ditt konto", min_length=PASSWORD_MIN_LENGTH)


@router.post("/konto")
async def change_password(old: str = Form("", max_length=200), new: str = Form("", max_length=200),
                          panel: Panel = Depends(get_panel)):
    try:
        await check_login(panel.db, panel.user["_id"], old)
        user = await set_panel_user(panel.db, "", panel.user["_id"], new, panel.user["role"])
    except HTTPException as e:
        text = "Det nuvarande lösenordet stämmer inte" if e.status_code == 401 else e.detail
        return panel.go("/admin/konto", f"{text}.")
    # Everybody else with the old password is logged out
    return await let_in(panel.request, panel.db, user, "/admin/konto", "Lösenordet är bytt.")


# --- Settings ---

async def save_setting(panel: Panel, **fields):
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": fields}, upsert=True)


@router.get("/installningar")
async def settings_page(panel: Panel = Depends(get_owner)):
    season = content.default_season()
    teams, weights = content.get_entries("teams", season), content.current.multipliers_for(season + 1)
    locked = sorted(season for season in content.current.results if content.current.is_locked(season))
    counts = Counter(team["division"] for team in teams)
    return await panel.page(
        "settings.html", "Inställningar", season=season, total=len(teams),
        divisions=[{"key": division, "name": content.division_name(division), "teams": counts[division],
                    "weight": weight} for division, weight in weights.items()],
        is_new_next_year=weights != content.current.multipliers_for(season), locked=listed(list(map(str, locked))),
        can_change_all=len(locked) < len(content.current.results),
        # What it takes to work out the ranking again in the browser
        table=[[team["short_name"], content.division_name(team["division"]), team["division"], team["points"],
                team["goal_difference"], team["goals_for"], team["team_name"], team["shirt"]] for team in teams if team["rank"]],
        accounts_open=content.current.can_register, measuring=content.current.measuring,
        backups=await panel.db["backups"].find({}, {"saved_at": 1}).sort("saved_at", -1).to_list(),
    )


@router.post("/installningar/vikter")
async def save_weights(request: Request, panel: Panel = Depends(get_owner)):
    """A season that is locked keeps the ones that it has"""
    form, first = await request.form(), content.default_season() + 1
    try:
        weights = {division: round(float(str(form[division]).replace(",", ".")), 1) for division in content.MULTIPLIERS}
    except (KeyError, ValueError):
        weights = {}
    if not weights or not all(0 <= weight <= 10 for weight in weights.values()):
        return panel.go("/admin/installningar", "Vikterna måste vara tal mellan 0 och 10. Inget är ändrat.")
    if list(weights.values()) != sorted(weights.values(), reverse=True):
        return panel.go("/admin/installningar", "En lägre serie kan inte väga mer än en högre. Inget är ändrat.")

    is_for_all = form.get("from") == "all"
    seasons = {season for season in content.current.results if is_for_all and not content.current.is_locked(season)}
    before = [content.current.multipliers_for(season) for season in seasons | {first}]
    if all(weights == old for old in before):
        return panel.go("/admin/installningar", "Vikterna är som förut.")
    changed = [f"{content.division_name(division)} {decimal(weight)}" for division, weight in weights.items()
               if any(weight != old[division] for old in before)]
    if is_for_all:
        await save_setting(panel, multipliers=weights, multipliers_from={})
        await panel.db["seasons"].update_many({"is_locked": False}, {"$unset": {"weights": ""}})
    else:
        await save_setting(panel, **{f"multipliers_from.{first}": weights})
    await content.content_changed(panel.db)
    which = "för alla säsonger som inte är låsta" if is_for_all else f"från {first}"
    await panel.log(f"Nya vikter {which}: {listed(changed)}")
    return panel.go("/admin/installningar", "Sparat. Alla säsonger som inte är låsta är omräknade." if is_for_all
                    else f"Sparat. De nya vikterna gäller från säsongen {first}.")


@router.post("/installningar/konton/{state}")
async def open_accounts(state: str, panel: Panel = Depends(get_owner)):
    allow = is_on(state)
    await save_setting(panel, accounts_open=allow)
    await panel.log("Besökare kan skapa konto" if allow else "Besökare kan inte längre skapa konto")
    return panel.go("/admin/installningar",
                    "Nu kan besökare skapa konto. Logga in syns på sajten inom några minuter." if allow
                    else "Nu kan ingen skapa konto. De som redan har ett kan logga in.")


@router.post("/installningar/kakor/{state}")
async def ask_about_cookies(state: str, panel: Panel = Depends(get_owner)):
    ask = is_on(state)
    await save_setting(panel, **{"measuring.ask": ask})
    await panel.log("Besökare får frågan om kakor" if ask else "Ingen får frågan om kakor, och inget mäts")
    return panel.go("/admin/installningar", "Nu får besökarna frågan om kakor." if ask
                    else "Nu får ingen frågan, och inga besök räknas.")


@router.post("/installningar/matning")
async def save_measuring(google: str = Form("", max_length=30), meta: str = Form("", max_length=30),
                         panel: Panel = Depends(get_owner)):
    google, meta = google.strip().upper(), meta.strip()
    if google and not re.fullmatch(r"G-[A-Z0-9]{4,20}", google):
        return panel.go("/admin/installningar#matning", "Mät-id:t från Google börjar med G-. Inget är ändrat.")
    if meta and not re.fullmatch(r"\d{5,20}", meta):
        return panel.go("/admin/installningar#matning", "Pixel-id:t från Meta är bara siffror. Inget är ändrat.")
    await save_setting(panel, **{"measuring.google": google, "measuring.meta": meta})
    await panel.log(f"Mätning: Google {google or 'av'}, Meta {meta or 'av'}")
    return panel.go("/admin/installningar#matning", "Sparat.")


def as_file(text: bytes, day: datetime) -> Response:
    name = f"fotbollsliv-{local(day):%Y-%m-%d}.json"
    return Response(text, media_type="application/json",
                    headers={**HEADERS, "Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/installningar/sakerhetskopia")
async def backup(panel: Panel = Depends(get_owner)):
    """Everything that is needed to build up the content again. No accounts."""
    return as_file(await automation.write_backup(panel.db), now_utc())


@router.get("/installningar/sakerhetskopia/{backup_id}")
async def backup_from_a_night(backup_id: str, panel: Panel = Depends(get_owner)):
    saved = await panel.db["backups"].find_one({"_id": backup_id})
    if not saved:
        return panel.go("/admin/installningar", "Kopian finns inte längre. De sju senaste sparas.")
    return as_file(gzip.decompress(saved["data"]), saved["saved_at"])


# --- What has been changed ---

WHOSE = {"": ("Alla", {}), "automatiken": ("Automatiken", {"by": "Automatiken"}),
         "personer": ("Ägare och redaktörer", {"by": {"$ne": "Automatiken"}})}


@router.get("/logg")
async def change_log(visa: str = "", panel: Panel = Depends(get_panel)):
    chosen = visa if visa in WHOSE else ""
    return await panel.page(
        "log.html", "Ändringslogg", chosen=chosen, choices=[(key, name) for key, (name, _) in WHOSE.items()],
        changes=await panel.db["changes"].find(WHOSE[chosen][1]).sort("at", -1).limit(200).to_list(),
    )
