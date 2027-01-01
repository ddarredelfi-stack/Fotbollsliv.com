"""
What Google knows about the site: what people look for, how they use it and which of our pages are in Google. The
automation asks every morning and saves the answers, so that nobody has to wait for Google in the admin panel. The
questions are in google_api.py.

The collection "google" has the latest answers, "google_pages" how it is with every page of ours, and "google_weeks" what
is kept for ever.
"""
import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import batched
from typing import Awaitable, Dict, List, Optional
from urllib.parse import unquote, urlsplit

import content
import google_api
import groups
import sharing
from config import DOMAIN, SITE_URL
from database import now_utc
from swedish import capital, decimal, in_words, listed, local, number, thousands

DAYS = 28  # In a period, so that there are as many Saturdays in all of them
MOST = 1000  # Rows of each kind that are saved, of the ones with the most clicks
LONG = 5000  # Rows that we look through for the next ones, since they have few clicks
NEAR = (8, 20)  # The places where a page is almost on the first page of Google
SHOWN = 100  # Searches in the panel
A_FEW = 5  # Questions without an answer. If there are more it is Google, and not one of our pages.
AT_ONCE = 20  # Questions about our pages. Google answers 600 in a minute and 2,000 in a day.
SECONDS = 26  # After this nothing more is asked, so that the automation ends in time
WEEKS = 68  # What Google remembers, which is 16 months
EVENTS = {  # What frontend/lib/consent.ts tells Analytics, and what it means
    "select_content": "Öppnar ett lag", "filter_table": "Filtrerar tabellen", "search": "Söker efter ett lag",
    "compare_teams": "Jämför två lag", "follow_team": "Börjar följa ett lag", "share": "Delar en sida",
}
NAMES = {  # The pages that are not about a team or in the blog, with an icon
    "": ("Startsidan", "home"), "tabell": ("Tabellen", "table"), "skytteliga": ("Skytteligan", "person"),
    "nyheter": ("Nyheterna", "news"), "jamfor": ("Jämför två lag", "people"), "om": ("Så räknar vi", "log"),
    "kontakt": ("Kontakt", "send"), "personuppgifter": ("Personuppgifter", "lock"), "blogg": ("Bloggen", "pen"),
    "mitt-lag": ("Mitt lag", "shirt"), "login": ("Logga in", "person"), "derbyn": ("Alla derbyn", "people"),
}
GROUPS = {"serie": "table", "lan": "shirt", "derby": "people"}  # Icons for the pages in groups.py
MOVED = {  # Addresses on the old site, and the page that they lead to. The rules are in vercel.json and app/team.tsx.
    "mer": "mitt-lag", "maratontabell": "tabell", "spelare": "skytteliga", "annonsera": "kontakt", "logga-in": "login",
    "registrera": "login", "team": "tabell",
}


# --- Our pages ---

def is_live() -> bool:
    """If this is the site that people find. The one for tests is not in Google, so there is nothing to ask about."""
    return (urlsplit(SITE_URL).hostname or "").removeprefix("www.") == DOMAIN


def page_of(address: str) -> str:
    """"lag/umea-ff" for https://www.fotbollsliv.com/lag/umea-ff?x=1. The first page is ""."""
    return unquote(urlsplit(address).path).strip("/")


def about_page(page: str) -> dict:
    """What it takes to show a page in a list. The name of one that is not ours is its address."""
    kind, _, key = page.partition("/")
    name, icon = NAMES.get(page, (f"/{page}", "clock"))
    if kind == "lag" and (found := content.latest_entry(key)) and found[1]["team_id"] == key:
        return {"page": page, "name": found[1]["team_name"], "shirt": found[1]["shirt"], "icon": "shirt", "team_id": key}
    if kind == "blogg" and (post := next((post for post in content.published_posts() if post["_id"] == key), None)):
        name, icon = post["title"], "pen"
    if found := groups.name_of_page(kind, key):
        name, icon = found, GROUPS[kind]
    return {"page": page, "name": name, "shirt": None, "icon": icon, "team_id": None}


def is_ours(page: str) -> bool:
    return about_page(page)["name"] != f"/{page}"


def where_it_leads(page: str) -> Optional[str]:
    """The page that somebody with an old address comes to. For a team the site finds out which one it is."""
    kind, _, rest = page.partition("/")
    if kind == "lag":
        team_id = content.find_team_id(rest)
        return f"lag/{team_id}" if team_id else None
    return MOVED.get(kind) if bool(rest) == (kind == "spelare") else None


# --- Asking for everything ---

@dataclass
class Fetched:
    numbers: List[str] = field(default_factory=list)  # From the latest period: "1 523 klick"
    pages: str = ""  # How many of ours that are in Google
    details: List[str] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)  # What can work another time
    closed: Dict[str, dict] = field(default_factory=dict)  # What a person has to do, with "key", "search" or "visits"
    known: dict = field(default_factory=dict)  # What we remember about Google until the next time
    goes_on: bool = False  # There are pages left to ask about

    async def attempt(self, part: str, answer: Awaitable):
        """One part that does not work must not stop the others"""
        try:
            return await answer
        except google_api.Closed as e:
            self.closed[part] = {"text": str(e), "url": e.url}
        except google_api.GoogleError as e:
            self.problems = list(dict.fromkeys([*self.problems, str(e)]))

    def summary(self) -> str:
        """Empty if there was nothing to get"""
        return " ".join(filter(None, [self.pages, self.numbers and f"{listed(self.numbers)} på {DAYS} dagar."]))


async def fetch(db, seconds: float = SECONDS) -> Fetched:
    """
    What we know about Google itself is saved next to how the automation is set: "site" is what Search Console calls us,
    "property" the number in Analytics that has worked and "closed" what does not work now.

    With no seconds it is only the numbers for the latest period, and not all the pages and the weeks before that.
    """
    fetched = Fetched()
    await fetched.attempt("key", fetch_all(db, fetched, seconds))
    changes = {**fetched.known, "closed": fetched.closed}
    await db["automations"].update_one({"_id": "google"}, {"$set": changes}, upsert=True)
    return fetched


async def fetch_all(db, fetched: Fetched, seconds: float):
    stop_at, property_id = time.monotonic() + seconds, content.current.settings.get("google_property")
    last = local(now_utc()).date() - google_api.DELAY
    async with google_api.connect() as client:
        if site := await fetched.attempt("search", google_api.find_site(client)):
            fetched.known["site"] = site
            last = await fetched.attempt("search", google_api.find_last_day(client, site)) or last
            await fetched.attempt("search", save_searches(db, client, site, last, fetched))
            await fetched.attempt("search", save_sitemap(db, client, site))
        if property_id:
            await fetched.attempt("visits", save_visits(db, client, property_id, last, fetched))
        if site and seconds:
            if is_live():
                await fetched.attempt("search", check_pages(db, client, site, stop_at, fetched))
            await fetched.attempt("search", save_weeks(db, client, site, last, stop_at, fetched))


def has_worked(state: dict, part: str) -> bool:
    """If Google has let us in there some time: "search" for Search Console, "visits" for Analytics or "key" for any"""
    return bool(part != "visits" and state.get("site") or part != "search" and state.get("property"))


def is_connected(state: dict) -> bool:
    """To both Search Console and Analytics"""
    property_id = content.current.settings.get("google_property")
    return bool(google_api.account() and not state.get("closed") and state.get("site")
                and property_id and state.get("property") == property_id)


# --- What people look for ---

def periods(last: date) -> tuple[tuple[date, date], tuple[date, date]]:
    """The first and the last day of the latest one, and of the one to compare it with"""
    first = last - timedelta(days=DAYS - 1)
    return (first, last), (first - timedelta(days=DAYS), first - timedelta(days=1))


def add_up(rows: List[dict]) -> List[dict]:
    """One row for each page. It can have several addresses, for example with and without www."""
    pages = {}
    for row in rows:
        page = page_of(row["page"])
        old = pages.get(page, {"clicks": 0, "views": 0, "place": 0})
        views = old["views"] + row["views"]
        place = (old["place"] * old["views"] + row["place"] * row["views"]) / views if views else 0
        pages[page] = {"page": page, "clicks": old["clicks"] + row["clicks"], "views": views, "place": place}
    return sorted(pages.values(), key=lambda each: (-each["clicks"], -each["views"]))


def almost_first(searches: List[dict], shown: List[dict]) -> List[dict]:
    """What many people look for and see, but too far down to click on it. "shown" has the pages of each search."""
    pages = {row["query"]: page_of(row["page"]) for row in sorted(shown, key=lambda row: row["views"])}
    return [{**row, "page": pages.get(row["query"])} for row in sorted(searches, key=lambda row: -row["views"])
            if NEAR[0] <= row["place"] <= NEAR[1]]


async def save_searches(db, client, site: str, last: date, fetched: Fetched):
    now, before = periods(last)
    days, searches, shown, pages = await asyncio.gather(
        google_api.find_searches(client, site, before[0], last, "date"),
        google_api.find_searches(client, site, *now, "query", most=LONG),
        google_api.find_searches(client, site, *now, "query", "page", most=LONG),
        google_api.find_searches(client, site, *now, "page", most=LONG),
    )
    await db["google"].replace_one({"_id": "sok"}, {
        "last": str(last), "fetched_at": now_utc(), "days": days, "searches": searches[:SHOWN],
        "almost": almost_first(searches, shown)[:SHOWN], "pages": add_up(pages)[:MOST],
    }, upsert=True)
    clicks = sum(day["clicks"] for day in days if day["date"] >= str(now[0]))
    fetched.numbers.append(number(clicks, "klick", "klick"))


async def save_sitemap(db, client, site: str):
    """How it went when Google fetched the list of our pages"""
    await db["google"].replace_one({"_id": "lista"}, {"found": await google_api.find_sitemap(client, site)}, upsert=True)


async def save_weeks(db, client, site: str, last: date, stop_at: float, fetched: Fetched):
    """Google forgets after a while, so what people have looked for is saved for every week, the latest one first"""
    monday = last - timedelta(days=(last.weekday() + 1) % 7 + 6)  # Of the latest week that has ended
    saved = await db["google_weeks"].find({"searches": {"$exists": True}}, {"_id": 1}).to_list()
    known = {week["_id"] for week in saved}

    async def save_week(day: date):
        searches, pages = await asyncio.gather(*(google_api.find_searches(
            client, site, day, day + timedelta(days=6), by, most=MOST) for by in ("query", "page")))
        await db["google_weeks"].update_one({"_id": str(day)}, {"$set": {
            "searches": [[row["query"], row["clicks"], row["views"], round(row["place"], 1)] for row in searches],
            "pages": [[row["page"], row["clicks"], row["views"], round(row["place"], 1)] for row in add_up(pages)],
        }}, upsert=True)

    missing = [day for n in range(WEEKS) if str(day := monday - timedelta(weeks=n)) not in known]
    for days in batched(missing, 5):
        if time.monotonic() > stop_at:
            fetched.goes_on = True
            break
        await asyncio.gather(*map(save_week, days))


# --- How they use the site ---

async def save_visits(db, client, property_id: str, last: date, fetched: Fetched):
    now, before = periods(last)
    totals, nothing = ("activeUsers", "sessions", "screenPageViews", "averageSessionDuration"), [0, 0, 0, 0]

    def only(name: str, **test) -> dict:
        return {"filter": {"fieldName": name, **test}}

    total, total_before, ways, does, screens, read, counties = await google_api.count_visits(client, property_id, [
        google_api.question(*now, *totals),
        google_api.question(*before, *totals),
        google_api.question(*now, "sessions", by="sessionDefaultChannelGroup"),
        google_api.question(*now, "eventCount", by="eventName",
                            only=only("eventName", inListFilter={"values": list(EVENTS)})),
        google_api.question(*now, "sessions", by="deviceCategory"),
        google_api.question(*now, "screenPageViews", by="pagePath", most=MOST,
                            only=only("pagePath", stringFilter={"matchType": "BEGINS_WITH", "value": "/lag/"})),
        google_api.question(*now, "sessions", by="region",
                            only=only("countryId", stringFilter={"matchType": "EXACT", "value": "SE"})),
    ])
    await db["google"].replace_one({"_id": "besok"}, {
        "last": str(last), "fetched_at": now_utc(), "now": total[0] if total else nothing,
        "before": total_before[0] if total_before else nothing, "ways": ways, "does": does, "screens": screens,
        "read": read, "counties": counties,
    }, upsert=True)
    fetched.numbers.append(number(round(total[0][0]) if total else 0, "besökare", "besökare"))
    fetched.known |= {"property": property_id, "measuring_ids": await find_measuring_ids(client, property_id)}


async def find_measuring_ids(client, property_id: str) -> Optional[List[str]]:
    """None if we do not know. Google has to have one more thing turned on for this, and it is not worth the trouble."""
    try:
        return await google_api.find_measuring_ids(client, property_id)
    except google_api.GoogleError:
        return None


# --- Which of our pages Google has ---

async def check_pages(db, client, site: str, stop_at: float, fetched: Fetched):
    """Ask about every page once a day, those that have waited the longest first"""
    pages, now, saved = sharing.every_page(), now_utc(), db["google_pages"]
    await saved.delete_many({"_id": {"$nin": pages}})  # They are not on the site any more
    before = {each["_id"]: each for each in await saved.find({}).to_list()}
    today, no_answer = local(now).date(), []
    queue = deque([page for page in pages if page not in before] + sorted(
        (page for page, each in before.items() if local(each["checked_at"]).date() < today),
        key=lambda page: before[page]["checked_at"]))

    async def ask_in_turn():
        while queue and len(no_answer) < A_FEW and time.monotonic() < stop_at:
            page = queue.popleft()
            try:
                found = await google_api.look_at(client, site, f"{SITE_URL}/{page}")
            except google_api.GoogleError as e:  # The page is as it was until tomorrow
                no_answer.append(e)
                continue
            if found["is_in"] or page not in before:
                found["gone_at"] = None
            elif before[page]["is_in"]:
                found |= {"gone_at": now, "is_seen": False}
                fetched.details.append(f"{about_page(page)['name']} har försvunnit ur Google")
            await saved.update_one({"_id": page}, {"$set": {**found, "checked_at": now}}, upsert=True)

    await asyncio.gather(*(ask_in_turn() for _ in range(AT_ONCE)))
    there, monday = await saved.count_documents({"is_in": True}), today - timedelta(days=today.weekday())
    await db["google_weeks"].update_one({"_id": str(monday)}, {"$set": {"there": there, "of": len(pages)}}, upsert=True)
    fetched.pages = f"{there} av {number(len(pages), 'sida', 'sidor')} finns i Google."
    if len(no_answer) >= A_FEW:
        raise no_answer[-1]
    fetched.goes_on = bool(queue)


async def find_gone(db) -> List[dict]:
    """The pages that have disappeared, and that nobody has said that they have seen"""
    return await db["google_pages"].find({"gone_at": {"$ne": None}, "is_seen": False}).sort("gone_at", -1).to_list()


# --- The most important numbers, for the panel ---

Figure = tuple[str, str, str, str]  # What it is, the number, how it has changed and the colour of that


def change(now: float, before: float) -> tuple[str, str]:
    """"Upp 23 %" and its colour, with the same words as when a team moves in the table. Empty with nothing to compare."""
    if not before:
        return "", ""
    percent = round(100 * (now / before - 1))
    if not percent:
        return "Samma som förut", ""
    return f"{'Upp' if percent > 0 else 'Ner'} {in_percent(thousands(abs(percent)))}", "up" if percent > 0 else "down"


def in_percent(text: str) -> str:
    return f"{text}\N{NO-BREAK SPACE}%"


def is_better(steps: float, better: str, worse: str) -> tuple[str, str]:
    """For a number that is not in percent. "steps" is how much better it is, and is less than 0 if it is worse."""
    return (better, "up") if steps > 0 else (worse, "down") if steps < 0 else ("Samma som förut", "")


def in_total(days: List[dict]) -> dict:
    clicks, views = sum(day["clicks"] for day in days), sum(day["views"] for day in days)
    return {"clicks": clicks, "views": views, "share": round(100 * clicks / views, 1) if views else 0,
            "place": round(sum(day["place"] * day["views"] for day in days) / views, 1) if views else 0}


def figures_for_searches(saved: dict) -> List[Figure]:
    """"saved" is what save_searches has saved"""
    first = str(periods(date.fromisoformat(saved["last"]))[0][0])
    now = in_total([day for day in saved["days"] if day["date"] >= first])
    before = in_total([day for day in saved["days"] if day["date"] < first])
    figures = [("klick från Google", thousands(now["clicks"]), *change(now["clicks"], before["clicks"])),
               ("visningar i Google", thousands(now["views"]), *change(now["views"], before["views"]))]
    if now["views"]:
        was, steps = in_percent(decimal(before["share"])), round(before["place"] - now["place"], 1)
        places = f"{decimal(abs(steps))} platser"
        figures += [
            ("av visningarna ger klick", in_percent(decimal(now["share"])),
             *(is_better(now["share"] - before["share"], f"Var {was}", f"Var {was}") if before["views"] else ("", ""))),
            ("plats i snitt", decimal(now["place"]),
             *(is_better(steps, f"{places} bättre", f"{places} sämre") if before["views"] else ("", ""))),
        ]
    return figures


def figures_for_visits(saved: dict) -> List[Figure]:
    """"saved" is what save_visits has saved"""
    names = ("besökare", "besök", "visade sidor")
    figures = [(name, thousands(round(now)), *change(now, before))
               for name, now, before in zip(names, saved["now"], saved["before"])]
    now, before = round(saved["now"][3]), round(saved["before"][3])
    steps = number(abs(now - before), "sekund", "sekunder")
    longer = is_better(now - before, f"{steps} längre", f"{steps} kortare") if before else ("", "")
    return [*figures, ("sekunder per besök", thousands(now), *longer)] if now else figures


async def figures_for_overview(db) -> List[Figure]:
    """Empty until Google has answered"""
    saved = {each["_id"]: each for each in await db["google"].find(
        {"_id": {"$in": ["sok", "besok"]}}, {"last": 1, "days": 1, "now": 1, "before": 1}).to_list()}
    figures = figures_for_searches(saved["sok"])[:2] if "sok" in saved else []
    if "besok" in saved:
        figures += figures_for_visits(saved["besok"])[:1]
    if pages := await db["google_pages"].count_documents({}):
        there, gone = await db["google_pages"].count_documents({"is_in": True}), len(await find_gone(db))
        figures.append((f"av {number(pages, 'sida', 'sidor')} finns i Google", thousands(there),
                        f"{capital(in_words(gone))} har försvunnit" if gone else "", "down"))
    return figures
