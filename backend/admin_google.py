"""
What people look for in Google, how they use the site and which of its pages that Google has. Everything is saved by
google_numbers.py, so the pages here never have to wait for Google. The exception is when somebody connects it.
"""
import re
from collections import Counter
from datetime import date, timedelta
from itertools import islice
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Form

import content
import google_api
import google_numbers
import sharing
from admin import Panel, get_owner, get_panel, only_from_the_panel, save_setting
from admin_teams import COUNTIES
from automation import JOBS, get_state
from clubs import make_slug
from database import now_utc
from google_numbers import DAYS, EVENTS, about_page, page_of
from swedish import MONTHS, SHORT_MONTHS, WEEKDAYS, capital, date_of, day_of, in_words, when

JOB = JOBS["google"]
TABS = [("", "Sök"), ("/besok", "Besök"), ("/sidor", "Sidor i Google")]
WEEKS = 7  # In the chart of our pages
WAYS = {  # What Analytics calls the ways to a site
    "Organic Search": "Sökmotorer", "Direct": "Direkt till adressen", "Organic Social": "Sociala medier",
    "Paid Social": "Sociala medier", "Organic Video": "Sociala medier", "Referral": "Länk från en annan sajt",
    "Email": "Mejl",
}
SCREENS = {"mobile": "Telefon", "desktop": "Dator", "tablet": "Surfplatta"}
WHY = {  # Why Google does not have a page, see google_api.why_not
    "unread": "Google har inte läst sidan än.",
    "refused": "Google har läst sidan men valt att inte ha med den just nu.",
    "same": "Google visar en annan sida i stället, eftersom de liknar varandra.",
    "missing": "Google hittade ingen sida på adressen. Säg till Claude.",
    "broken": "Sidan svarade inte när Google läste den. Säg till Claude om det händer igen.",
    "closed": "Sidan säger åt Google att inte ta med den. Säg till Claude.",
}

router = APIRouter(prefix="/admin/google", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])


async def show(panel: Panel, tab: str, template: str, part: str, saved: Optional[dict] = None, **context):
    """"part" is where the numbers come from: "search" or "visits". If it has stopped working they are not from today."""
    state = await get_state(panel.db, JOB)
    closed = state.get("closed", {}) if google_numbers.has_worked(state, part) else {}
    return await panel.page(
        template, "Google", tabs=TABS, tab=tab, problem=next((closed[key]["text"] for key in ("key", part) if key in closed), ""),
        period=saved and f"{DAYS} dagar till och med {date_of(saved['last'])}, jämfört med de {DAYS} dagarna före.", **context)


def long_day(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"


# --- What people look for ---

def make_chart(saved: dict) -> dict:
    """One bar for each day, in percent of the chart so that it can have any width. Google leaves out days with nothing."""
    counted = {row["date"]: row for row in saved["days"]}
    first, _ = google_numbers.periods(date.fromisoformat(saved["last"]))[0]
    days = [first + timedelta(days=n) for n in range(DAYS)]
    rows = [counted.get(str(day), {"clicks": 0, "views": 0}) for day in days]
    top, width = max(row["clicks"] for row in rows), 100 / DAYS
    best = next((n for n, row in enumerate(rows) if top and row["clicks"] == top), None)
    return {
        "width": f"{width:.3f}", "bar": f"{0.78 * width:.3f}",
        "best": f"Flest klick: {long_day(days[best])}, {top} klick" if top else "",
        "bars": [{
            "x": f"{n * width:.3f}", "left": f"{(n + 0.11) * width:.3f}", "middle": f"{(n + 0.5) * width:.3f}",
            "y": f"{100 - 100 * row['clicks'] / (top or 1):.2f}", "height": f"{100 * row['clicks'] / (top or 1) + 6:.2f}",
            "clicks": row["clicks"], "views": row["views"], "text": capital(long_day(day)), "is_best": n == best,
            "label": f"{day.day} {SHORT_MONTHS[day.month - 1]}" if n % 7 == 0 else "",
        } for n, (day, row) in enumerate(zip(days, rows))],
    }


@router.get("")
async def searches_page(panel: Panel = Depends(get_panel)):
    if not await panel.db["google"].find_one({}, {"_id": 1}):
        return panel.go("/admin/google/koppla")
    saved = await panel.db["google"].find_one({"_id": "sok"})
    return await show(
        panel, "", "google_search.html", "search", saved,
        figures=google_numbers.figures_for_searches(saved) if saved else [], chart=saved and make_chart(saved),
        searches=saved["searches"] if saved else [],
        pages=[{**row, **about_page(row["page"])} for row in saved["pages"][:10]] if saved else [],
        almost=[{**row, "name": "–" if row["page"] is None else about_page(row["page"])["name"]}
                for row in saved["almost"][:6]] if saved else [],
    )


# --- How they use the site ---

def in_swedish(rows: List[list], names: Dict[str, str]) -> List[tuple[str, int, int]]:
    """A name, how many and how much of the whole that is, in percent. What we have no name for is last."""
    counts = Counter()
    for name, count in rows:
        counts[names.get(name, "Övrigt")] += round(count)
    total = counts.total() or 1
    return [(name, count, round(100 * count / total))
            for name, count in sorted(counts.items(), key=lambda each: (each[0] == "Övrigt", -each[1]))]


def most_read(rows: List[list]) -> List[tuple[dict, int]]:
    """The teams. An address on the old site counts as the one that it leads to."""
    counts = Counter()
    for address, count in rows:
        if team_id := content.find_team_id(page_of(address).removeprefix("lag/")):
            counts[team_id] += round(count)
    return [(content.latest_entry(team_id)[1], count) for team_id, count in counts.most_common(6)]


def most_common_counties(rows: List[list]) -> List[tuple[str, int]]:
    """Analytics calls them "Skane County" """
    names = {make_slug(county): county for county in COUNTIES}
    found = [(names.get(make_slug(region.removesuffix(" County"))), round(count)) for region, count in rows]
    return [(county, count) for county, count in found if county][:5]


@router.get("/besok")
async def visits_page(panel: Panel = Depends(get_panel)):
    saved = await panel.db["google"].find_one({"_id": "besok"})
    has_visits = saved and saved["now"][1]
    return await show(
        panel, "/besok", "google_visits.html", "visits", saved, is_connected=bool(saved),
        figures=google_numbers.figures_for_visits(saved) if has_visits else [],
        read=most_read(saved["read"]) if has_visits else [], ways=in_swedish(saved["ways"], WAYS) if has_visits else [],
        does=[(EVENTS[name], round(count)) for name, count in saved["does"]] if has_visits else [],
        screens=in_swedish(saved["screens"], SCREENS) if has_visits else [],
        counties=most_common_counties(saved["counties"]) if has_visits else [],
    )


# --- Which of our pages Google has ---

def hang_up(pages: Dict[str, dict]) -> List[dict]:
    """The shirts of all teams, one group for each division and then one for each season that others were in the latest.
    A pale shirt is missing in Google."""
    groups, known = [], set()
    for season in sorted(content.shown_seasons(), reverse=True):
        teams = [team for team in content.get_entries("teams", season) if team["team_id"] not in known]
        if known:
            groups.append((f"Senast {season}", teams))
        else:
            groups += [(content.division_name(division), [team for team in teams if team["division"] == division])
                       for division in content.divisions_of(teams)]
        known |= {team["team_id"] for team in teams}
    return [{"name": name, "teams": [
        {"name": team["team_name"], "shirt": team["shirt"], **how_it_is(pages.get(f"lag/{team['team_id']}"))}
        for team in teams]} for name, teams in groups if teams]


def how_it_is(page: Optional[dict]) -> dict:
    """What it says when somebody points at the shirt"""
    if page is None:
        text = "är inte kollad än"
    elif page["is_in"]:
        text = "finns i Google"
    elif page["gone_at"]:
        text = f"försvann ur Google {day_of(page['gone_at'])}"
    else:
        text = "väntar på att Google ska läsa sidan" if page["why"] == "unread" else "är inte med i Google"
    return {"is_in": bool(page and page["is_in"]), "text": text}


def make_weeks(weeks: List[dict]) -> List[dict]:
    """How many of our pages there were in the end of each week, the latest one last"""
    width = 100 / WEEKS
    return [{
        "week": date.fromisoformat(week["_id"]).isocalendar().week, "count": week["there"],
        "x": f"{(n + 0.085) * width:.2f}", "middle": f"{(n + 0.5) * width:.2f}",
        "y": f"{100 - 100 * week['there'] / week['of']:.2f}", "height": f"{100 * week['there'] / week['of'] + 6:.2f}",
    } for n, week in enumerate(reversed(weeks))]


def where_it_goes(page: str) -> tuple[str, str, str]:
    """What happens with somebody who comes to an address on the old site"""
    leads_to = google_numbers.where_it_leads(page)
    if leads_to is not None:
        return f"Skickas till {about_page(leads_to)['name']}", "ok", "check"
    kind = page.partition("/")[0]
    text = {"lag": "Laget har ingen sida än", "blogg": "Inlägget är inte inlagt än"}.get(kind, "Sidan finns inte längre")
    return text, "warn", "clock"


@router.get("/sidor")
async def pages_page(panel: Panel = Depends(get_panel)):
    saved = {page["_id"]: page for page in await panel.db["google_pages"].find({}).to_list()}
    pages = [{**about_page(page), **saved[page], "text": WHY.get(saved[page]["why"], "")}
             for page in sharing.every_page() if page in saved]
    missing = [page for page in pages if not page["is_in"]]
    gone = [page for page in missing if page["gone_at"] and not page["is_seen"]]
    waiting = [page for page in missing if page["why"] == "unread" and page not in gone]
    weeks = await panel.db["google_weeks"].find(
        {"there": {"$exists": True}}, {"there": 1, "of": 1}).sort("_id", -1).limit(WEEKS).to_list()
    searches = await panel.db["google"].find_one({"_id": "sok"}, {"pages": 1}) or {"pages": []}
    old = islice((row for row in searches["pages"] if row["clicks"] and not google_numbers.is_ours(row["page"])), 10)
    sitemap, is_live = await panel.db["google"].find_one({"_id": "lista"}), google_numbers.is_live()
    return await show(
        panel, "/sidor", "google_pages.html", "search", is_live=is_live, groups=hang_up(saved),
        checked=when(max(page["checked_at"] for page in pages)) if pages else "", found=len(pages) - len(missing),
        total=len(sharing.every_page()), gone=gone, waiting=waiting,
        rest=[page for page in missing if page not in gone and page not in waiting], weeks=make_weeks(weeks),
        old=[(f"/{row['page']}", row["clicks"], where_it_goes(row["page"])) for row in old], has_list=bool(is_live and sitemap),
        sitemap=sitemap and sitemap["found"],
    )


@router.post("/sidor/sett")
async def seen(panel: Panel = Depends(get_panel)):
    """Somebody knows that the pages have disappeared, so that the line on the start page can disappear too"""
    await panel.db["google_pages"].update_many({"gone_at": {"$ne": None}}, {"$set": {"is_seen": True}})
    return panel.go("/admin/google/sidor", "Klart. Sidorna står längre ner tills de är tillbaka.")


# --- To let the panel in at Google ---

def step(is_done: bool, has_stopped: bool = False) -> dict:
    """One of the four, and how it goes for it"""
    return {"is_done": is_done, "status": ("Klart", "ok", "check") if is_done else
            ("Fungerar inte", "danger", "warning") if has_stopped else ("Väntar på dig", "warn", "clock")}


@router.get("/koppla")
async def connect_page(panel: Panel = Depends(get_panel)):
    state, property_id = await get_state(panel.db, JOB), content.current.settings.get("google_property", "")
    closed, address = state.get("closed", {}), google_api.account()
    problems = {part: closed.get(part, {"text": "", "url": ""}) for part in ("key", "search", "visits")}
    if google_api.has_key() and not address:
        problems["key"] = {"text": google_api.problem_with_key(), "url": ""}
    has_site = bool(state.get("site")) and "search" not in closed
    has_visits = bool(property_id) and state.get("property") == property_id and "visits" not in closed
    ids, measured = state.get("measuring_ids") or [], content.current.measuring["google"]
    return await panel.page(
        "google_connect.html", "Google", is_connected=google_numbers.is_connected(state),
        address="" if problems["key"]["text"] else address, property_id=property_id, problems=problems,
        wrong_id=measured not in ids and ids and ids[0], measured=measured,
        has_numbers=bool(await panel.db["google"].find_one({}, {"_id": 1})), steps={
            "file": step(google_api.has_key()), "key": step(bool(address) and "key" not in closed, google_api.has_key()),
            "search": step(has_site, google_numbers.has_worked(state, "search")),
            "visits": step(has_visits, "visits" in closed and google_numbers.has_worked(state, "visits")),
        },
    )


@router.post("/koppla")
async def connect(property_id: str = Form("", alias="property", max_length=40), panel: Panel = Depends(get_owner)):
    """Save which numbers to get from Analytics, and see at once if Google lets us in"""
    here, property_id = "/admin/google/koppla", property_id.strip().removeprefix("properties/")
    if property_id and not re.fullmatch("[0-9]{6,15}", property_id):
        return panel.go(here, "Egendomens nummer är bara siffror. Det som börjar med G- är mät-id:t. Inget är ändrat.")
    if property_id != content.current.settings.get("google_property", ""):
        await save_setting(panel, google_property=property_id)
        await panel.log(f"Google Analytics: egendom {property_id or 'borttagen'}")
        await content.refresh(panel.db)
    if not google_api.account():
        return panel.go(here, "Sparat. Nu saknas bara nyckeln i Vercel.")

    found = await google_numbers.fetch(panel.db, seconds=0)
    if found.numbers:  # The automation takes the rest
        await panel.db["automations"].update_one({"_id": JOB.key}, {"$set": {"next_run_at": now_utc()}})
    if google_numbers.is_connected(await get_state(panel.db, JOB)):
        return panel.go("/admin/google", "Google är kopplat. Historiken fylls på inom en halvtimme.")
    if found.problems:
        return panel.go(here, f"Sparat, men {found.problems[0][0].lower()}{found.problems[0][1:]} Försök igen om en stund.")
    left = len(found.closed) or 1
    return panel.go(here, f"Sparat. {capital(in_words(left, 'ett'))} steg är kvar.")
