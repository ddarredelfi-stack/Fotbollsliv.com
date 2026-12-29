"""
The admin panel: log in, see what is going on and control the automations. What visitors read is in admin_content.py.

The pages are made here on the server and work without JavaScript. An owner can do everything, an editor everything but
settings and people.
"""
import hashlib
import json
import re
import secrets
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, StrictUndefined

import automation
import content
import news
from accounts import check_login, create_user, make_session_id, new_password, start_session
from automation import JOBS, RETRIES, by_name, get_state, next_time, number, played
from config import ADMIN_SETUP_CODE, CRON_SECRET, ROOT_DIR, STOCKHOLM
from content import normalize_name
from database import find_db, log_change, now_utc

COOKIE = "admin_session"
MESSAGE_COOKIE = "admin_message"
SESSION_SECONDS = 14 * 24 * 3600
PASSWORD_MIN_LENGTH = 12  # Longer than for visitors, since these accounts can change the site
ROLES = {"owner": "Ägare", "editor": "Redaktör"}
SILENT = timedelta(hours=24)  # Then somebody has to look at a news source
STOPPED = timedelta(hours=1)  # Without a call from the schedule

HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' https:; "
                               "form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex",
}

MENU = [  # Name, address and icon. Only owners see the last two groups in full.
    ("Hem", [("Översikt", "/admin", "home"), ("Godkännanden", "/admin/godkannanden", "check")]),
    ("Innehåll", [("Tabeller", "/admin/tabeller", "table"), ("Nyheter", "/admin/nyheter", "news"),
                  ("Blogg", "/admin/blogg", "pen"), ("Annonser", "/admin/annonser", "ad")]),
    ("Automatik", [("Automationer", "/admin/automationer", "bolt")]),
    ("Styrning", [("Användare", "/admin/anvandare", "people"), ("Inställningar", "/admin/installningar", "settings"),
                  ("Ändringslogg", "/admin/logg", "log")]),
]
ONLY_FOR_OWNERS = {"Användare", "Inställningar"}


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

MONTHS = ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november",
          "december"]
SHORT_MONTHS = ["jan", "feb", "mars", "apr", "maj", "juni", "juli", "aug", "sep", "okt", "nov", "dec"]
WEEKDAYS = ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"]

SCHEDULES = {  # The choices in the panel
    "10": "Var tionde minut", "30": "Varje halvtimme", "60": "Varje timme", "180": "Var tredje timme",
    "360": "Var sjätte timme", "day": "Varje dag", **{f"day-{n}": f"Varje {day}" for n, day in enumerate(WEEKDAYS)},
}


def when(moment: datetime) -> str:
    """"i dag 05:30" or "3 jan 05:30" """
    moment, today = moment.astimezone(STOCKHOLM), now_utc().astimezone(STOCKHOLM).date()
    day = {-1: "i går", 0: "i dag", 1: "i morgon"}.get((moment.date() - today).days)
    if not day:
        year = f" {moment.year}" if moment.year != today.year else ""
        day = f"{moment.day} {SHORT_MONTHS[moment.month - 1]}{year}"
    return f"{day} {moment:%H:%M}"


def long_date(moment: datetime) -> str:
    """"Söndag 27 december · vecka 52" """
    day = moment.astimezone(STOCKHOLM)
    return f"{WEEKDAYS[day.weekday()].capitalize()} {day.day} {MONTHS[day.month - 1]} · vecka {day.isocalendar().week}"


def for_input(moment: Optional[datetime]) -> str:
    """The way a date field wants it"""
    return f"{moment.astimezone(STOCKHOLM):%Y-%m-%dT%H:%M}" if moment else ""


def thousands(count: float) -> str:
    return f"{count:,}".replace(",", "\N{NO-BREAK SPACE}")


def schedule_choice(schedule: dict) -> str:
    """Its key in SCHEDULES"""
    if "every" in schedule:
        return str(schedule["every"])
    return f"day-{schedule['weekday']}" if "weekday" in schedule else "day"


def describe_schedule(schedule: dict) -> str:
    text = SCHEDULES.get(schedule_choice(schedule)) or f"Var {schedule['every']}:e minut"
    return f"{text} {schedule['at']}" if "at" in schedule else text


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
templates.filters.update(
    when=when, for_input=for_input, thousands=thousands, schedule=describe_schedule, urldecode=unquote
)
# In the addresses of the files, so that the browser fetches them again when they have changed
version = hashlib.sha256(b"".join((ROOT_DIR / "static" / name).read_bytes() for name in ("admin.css", "admin.js")))
templates.globals.update(number=number, ROLES=ROLES, VERSION=version.hexdigest()[:10])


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


async def find_todos(db) -> List[Todo]:
    todos, settings, now = [], content.current.settings, now_utc()

    if settings.get("paused"):
        todos.append(Todo("Nödstoppet är på. Inget uppdateras av sig självt.", "Automationer", "/admin/automationer"))
    elif not CRON_SECRET:
        todos.append(Todo("Automatiken är inte påslagen. CRON_SECRET saknas på servern.", "Automationer",
                          "/admin/automationer"))
    elif "last_tick_at" not in settings:
        todos.append(Todo("Automatiken har inte startat än.", "Automationer", "/admin/automationer"))
    elif now - settings["last_tick_at"] > STOPPED:
        todos.append(Todo(f"Automatiken har stannat. Den hördes av senast {when(settings['last_tick_at'])}.",
                          "Automationer", "/admin/automationer"))

    waiting = db["approvals"].find({"status": "waiting"}, {"results": 0})
    for question in await waiting.sort("created_at", 1).to_list():
        todos.append(Todo(f"Säsongen {question['season']}: {question['reasons'][0]}", "Godkännanden",
                          f"/admin/godkannanden/{question['_id']}"))

    states = {job.key: await get_state(db, job) for job in JOBS.values()}
    for key, state in states.items():
        if state["on"] and state["failures"] > RETRIES:
            todos.append(Todo(f"{JOBS[key].name} fungerar inte sedan {when(state['failing_since'])}", "Automationer",
                              f"/admin/automationer/{key}"))

    sources = {source["name"] for source in news.get_sources() if source["on"]}
    for source in states["nyheter"]["sources"]:
        if source["name"] in sources and source["silent_since"] and now - source["silent_since"] > SILENT:
            todos.append(Todo(f"{source['name']} har inte svarat sedan {when(source['silent_since'])}", "Nyheter",
                              "/admin/nyheter"))

    season = max(content.current.results)
    for what, names in find_missing(season).items():
        if names:
            text = ", ".join(names[:3]) + (f" och {len(names) - 3} till" if len(names) > 3 else "")
            todos.append(Todo(f"{what} saknas för {text}", "Tabeller", f"/admin/tabeller/{season}"))
    return todos


def find_missing(season: int) -> dict[str, List[str]]:
    """The names of the teams that somebody has to choose something for"""
    teams = content.current.results[season]["teams"]
    return {
        "Län": [team["team_name"] for team in teams if not team["county"]],
        "Färger": [team["team_name"] for team in teams
                   if "shirt" not in content.current.facts.get(content.make_team_id(team["team_name"]), {})],
    }


# --- Who is using the panel ---

@dataclass
class Panel:
    request: Request
    db: object
    user: dict

    @property
    def is_owner(self) -> bool:
        return self.user["role"] == "owner"

    async def page(self, template: str, area: str, title: str = "", status_code: int = 200, **context) -> HTMLResponse:
        """"area" is the name in the menu"""
        todos = await find_todos(self.db)
        message = self.request.cookies.get(MESSAGE_COOKIE)
        response = render(
            template, status_code, area=area, title=title or area, user=self.user, is_owner=self.is_owner, todos=todos,
            menu=[(heading, [item for item in items if self.is_owner or item[0] not in ONLY_FOR_OWNERS])
                  for heading, items in MENU],
            counts=Counter(todo.area for todo in todos), message=unquote(message or ""),
            paused=content.current.settings.get("paused", False), **context,
        )
        if message:
            response.delete_cookie(MESSAGE_COOKIE, path="/admin")
        return response

    def go(self, path: str, message: str = "") -> RedirectResponse:
        """Show another page after a change, with a message on top"""
        response = RedirectResponse(path, 303, HEADERS)
        if message:
            response.set_cookie(MESSAGE_COOKIE, quote(message), 60, path="/admin", httponly=True, samesite="lax")
        return response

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


async def let_in(request: Request, db, user: dict) -> RedirectResponse:
    token = await start_session(db, user, SESSION_SECONDS, admin=True)
    response = RedirectResponse("/admin", 303, HEADERS)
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

def job_status(job: automation.Job, state: dict) -> tuple[str, str]:
    """A word, and the colour of it"""
    last = state["last_run"]
    if (state.get("running_until") or now_utc()) > now_utc():
        return "Kör nu", "neutral"
    if not state["on"]:
        return "Avstängd", "muted"
    if content.current.settings.get("paused"):
        return "Stoppad", "warn"
    if state["failures"]:
        return ("Fungerar inte", "danger") if state["failures"] > RETRIES else ("Försöker igen", "warn")
    if not last:
        return "Inte körd än", "muted"
    return ("Väntar på ditt ja", "warn") if last["status"] == "waiting" else ("Igång", "ok")


async def job_rows(db) -> List[dict]:
    states = [(job, await get_state(db, job)) for job in JOBS.values()]
    return [{"job": job, "state": state, "status": job_status(job, state)} for job, state in states]


@router.get("")
async def overview(panel: Panel = Depends(get_panel)):
    season, day_ago = content.default_season(), now_utc() - timedelta(days=1)
    teams = content.get_entries("teams", season)
    jobs = await job_rows(panel.db)
    return await panel.page(
        "overview.html", "Översikt", today=long_date(now_utc()), season=season, jobs=jobs,
        running=sum(row["state"]["on"] and row["state"]["failures"] <= RETRIES for row in jobs),
        teams=len(teams), matches=sum(team["matches_played"] for team in teams) // 2,
        goals=sum(team["goals_for"] for team in teams),
        new_articles=await panel.db["news"].count_documents({"found_at": {"$gt": day_ago}}),
        sources=sum(source["on"] for source in news.get_sources()),
        accounts=await panel.db["users"].count_documents({}),
        devices=await panel.db["push_tokens"].count_documents({"enabled": True}),
        changes=await panel.db["changes"].find({}).sort("at", -1).limit(6).to_list(),
    )


# --- Approvals ---

@router.get("/godkannanden")
async def approvals(panel: Panel = Depends(get_panel)):
    found = await panel.db["approvals"].find({}, {"results": 0}).sort("created_at", -1).limit(100).to_list()
    return await panel.page(
        "approvals.html", "Godkännanden", waiting=[doc for doc in found if doc["status"] == "waiting"],
        done=[doc for doc in found if doc["status"] != "waiting"],
    )


def compare(old: Optional[dict], new: dict) -> List[dict]:
    """The teams that differ, the strange ones first"""
    before, after = by_name(old), by_name(new)
    rows = [{"name": name, "division": (after.get(name) or before[name])["division"],
             "before": describe_team(before.get(name)), "after": describe_team(after.get(name))}
            for name in before | after]
    return sorted((row for row in rows if row["before"] != row["after"]), key=lambda row: "–" not in row.values())


@router.get("/godkannanden/{approval_id}")
async def approval(approval_id: str, panel: Panel = Depends(get_panel)):
    question = await panel.db["approvals"].find_one({"_id": approval_id})
    if not question:
        return panel.go("/admin/godkannanden", "Frågan finns inte längre. Tabellerna har ändrats sedan dess.")
    new, old = question["results"], content.current.results.get(question["season"])
    before = {(p["player_name"], p["team_name"]): p["goals"] for p in (old or {"scorers": []})["scorers"]}
    after = {(p["player_name"], p["team_name"]): p["goals"] for p in new["scorers"]}
    return await panel.page(
        "approval.html", "Godkännanden", f"Säsongen {question['season']}", question=question, teams=compare(old, new),
        players=[{"name": key[0], "team": key[1], "before": before.get(key, "–"), "after": after.get(key, "–")}
                 for key in before | after if before.get(key) != after.get(key)],
    )


@router.post("/godkannanden/{approval_id}")
async def decide(approval_id: str, answer: str = Form(), panel: Panel = Depends(get_panel)):
    question = await automation.decide(panel.db, approval_id, answer == "yes", panel.user["name"])
    if not question:
        return panel.go("/admin/godkannanden", "Frågan är redan besvarad, eller ersatt av en nyare.")
    if answer == "yes":
        return panel.go("/admin/godkannanden", f"Klart. Tabellerna för {question['season']} är publicerade.")
    return panel.go("/admin/godkannanden", "Klart. De gamla tabellerna ligger kvar tills Wikipedia ändras igen.")


# --- Automations ---

def find_job(key: str) -> automation.Job:
    if key not in JOBS:
        raise PanelError(404, "Sidan finns inte", "Det finns ingen automation med det namnet.")
    return JOBS[key]


@router.get("/automationer")
async def automations(panel: Panel = Depends(get_panel)):
    return await panel.page(
        "automations.html", "Automationer", jobs=await job_rows(panel.db),
        runs=await panel.db["runs"].find({}).sort("started_at", -1).limit(15).to_list(), names=JOBS,
        last_tick=content.current.settings.get("last_tick_at"),
    )


@router.get("/automationer/{key}")
async def automation_page(key: str, panel: Panel = Depends(get_panel)):
    job = find_job(key)
    state = await get_state(panel.db, job)
    return await panel.page(
        "automation.html", "Automationer", job.name, job=job, state=state, status_now=job_status(job, state),
        schedules=SCHEDULES, choice=schedule_choice(state["schedule"]), stuck=state["failures"] > RETRIES,
        runs=await panel.db["runs"].find({"job": key}).sort("started_at", -1).limit(20).to_list(),
    )


@router.post("/automationer/{key}")
async def save_automation(key: str, on: bool = Form(False), wait_for_yes: bool = Form(False), often: str = Form(),
                          at: str = Form(""), panel: Panel = Depends(get_panel)):
    job = find_job(key)
    if often not in SCHEDULES:
        raise PanelError(400, "Det gick inte", "Välj hur ofta automationen ska köras.")
    schedule = {"every": int(often)} if often.isdigit() else {"at": at}
    if often.startswith("day-"):
        schedule["weekday"] = int(often[-1])
    if "at" in schedule and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        return panel.go(f"/admin/automationer/{key}", "Fyll i ett klockslag, till exempel 05:30.")
    ask = wait_for_yes and job.can_ask
    fields = {"on": on, "ask": ask, "schedule": schedule, "next_run_at": next_time(schedule, now_utc())}
    await panel.db["automations"].update_one({"_id": key}, {"$set": fields}, upsert=True)
    await panel.log(f"{job.name}: {'på' if on else 'av'}, {describe_schedule(schedule).lower()}"
                    + (", frågar alltid först" if ask else ""))
    return panel.go(f"/admin/automationer/{key}", "Sparat.")


@router.post("/automationer/{key}/kor")
async def run_now(key: str, panel: Panel = Depends(get_panel)):
    run = await automation.run_job(panel.db, find_job(key), panel.user["name"])
    return panel.go(f"/admin/automationer/{key}", run["summary"] if run else "Den kör redan. Titta igen om en stund.")


@router.post("/nodstopp")
async def emergency_stop(stop: bool = Form(), panel: Panel = Depends(get_panel)):
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": {"paused": stop}}, upsert=True)
    await panel.log("Nödstoppet är på" if stop else "Nödstoppet är av")
    return panel.go("/admin/automationer", "Allt är stoppat. Sajten visar det som redan är publicerat." if stop
                    else "Automatiken är igång igen.")


# --- People ---

@router.get("/anvandare")
async def people(q: str = "", panel: Panel = Depends(get_owner)):
    fields = {"name": 1, "role": 1, "created_at": 1}
    query = {"_id": {"$regex": re.escape(normalize_name(q.strip()))}}
    return await panel.page(
        "people.html", "Användare", min_length=PASSWORD_MIN_LENGTH, q=q,
        team=await panel.db["users"].find({"role": {"$in": list(ROLES)}}, fields).sort("name", 1).to_list(),
        found=await panel.db["users"].find(query, fields).sort("_id", 1).limit(20).to_list() if q.strip() else [],
        accounts=await panel.db["users"].count_documents({}),
    )


@router.post("/anvandare")
async def add_person(name: str = Form("", max_length=100), email: str = Form("", max_length=254),
                     password: str = Form("", max_length=200), role: str = Form(), panel: Panel = Depends(get_owner)):
    try:
        if role not in ROLES:
            raise HTTPException(400, "Välj en roll")
        if normalize_name(email.strip()) == panel.user["_id"]:
            raise HTTPException(400, "Ditt eget lösenord byter du under ditt namn i menyn")
        user = await set_panel_user(panel.db, name, email, password, role)
    except HTTPException as e:
        return panel.go("/admin/anvandare", f"{e.detail}.")
    await panel.log(f"{user['name']} har tillgång till panelen som {ROLES[role].lower()}")
    return panel.go("/admin/anvandare", f"{user['name']} kan logga in med det nya lösenordet.")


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
    return await panel.page("account.html", "", "Ditt konto", min_length=PASSWORD_MIN_LENGTH)


@router.post("/konto")
async def change_password(old: str = Form("", max_length=200), new: str = Form("", max_length=200),
                          panel: Panel = Depends(get_panel)):
    try:
        await check_login(panel.db, panel.user["_id"], old)
        user = await set_panel_user(panel.db, "", panel.user["_id"], new, panel.user["role"])
    except HTTPException as e:
        text = "Det nuvarande lösenordet stämmer inte" if e.status_code == 401 else e.detail
        return panel.go("/admin/konto", f"{text}.")
    return await let_in(panel.request, panel.db, user)  # Everybody else with the old password is logged out


# --- Settings ---

@router.get("/installningar")
async def settings_page(panel: Panel = Depends(get_owner)):
    return await panel.page("settings.html", "Inställningar", weights=content.current.multipliers,
                            standard=content.MULTIPLIERS,
                            accounts_open=content.current.settings.get("accounts_open", False))


@router.post("/installningar/konton")
async def open_accounts(allow: bool = Form(), panel: Panel = Depends(get_owner)):
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": {"accounts_open": allow}}, upsert=True)
    await panel.log("Besökare kan skapa konto" if allow else "Besökare kan inte längre skapa konto")
    return panel.go("/admin/installningar", "Nu kan besökare skapa konto." if allow
                    else "Nu kan ingen skapa konto. De som redan har ett kan logga in.")


@router.post("/installningar/vikter")
async def save_weights(request: Request, panel: Panel = Depends(get_owner)):
    form = await request.form()
    try:
        weights = {division: float(str(form[division]).replace(",", ".")) for division in content.MULTIPLIERS}
    except (KeyError, ValueError):
        weights = {}
    if not weights or not all(0 <= weight <= 10 for weight in weights.values()):
        return panel.go("/admin/installningar", "Vikterna måste vara tal mellan 0 och 10. Inget är ändrat.")
    if list(weights.values()) != sorted(weights.values(), reverse=True):
        return panel.go("/admin/installningar", "En lägre division kan inte väga mer än en högre. Inget är ändrat.")
    changed = [f"{division} {weight:g}" for division, weight in weights.items()
               if weight != content.current.multipliers[division]]
    if not changed:
        return panel.go("/admin/installningar", "Vikterna är som förut.")
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": {"multipliers": weights}}, upsert=True)
    await content.content_changed(panel.db)
    await panel.log(f"Nya vikter: {', '.join(changed)}")
    return panel.go("/admin/installningar", "Sparat. Rankingen är omräknad för alla säsonger.")


@router.get("/installningar/sakerhetskopia")
async def backup(panel: Panel = Depends(get_owner)):
    """Everything that is needed to build up the content again. No accounts."""
    names = ("posts", "ads", "settings", "automations")
    data = {name: await panel.db[name].find({}, {"used_setup_codes": 0}).to_list() for name in names}
    data["seasons"] = [content.current.results[season] for season in sorted(content.current.results)]
    text = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    name = f"fotbollsliv-{now_utc().astimezone(STOCKHOLM):%Y-%m-%d}.json"
    return Response(text, media_type="application/json",
                    headers={**HEADERS, "Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/logg")
async def change_log(panel: Panel = Depends(get_panel)):
    return await panel.page("log.html", "Ändringslogg",
                            changes=await panel.db["changes"].find({}).sort("at", -1).limit(200).to_list())
