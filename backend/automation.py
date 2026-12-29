"""
What the site does by itself. Vercel calls /api/cron/tick every ten minutes (see vercel.json), which runs the
automations whose time has come. In the admin panel they can be turned off, get another schedule and be run at once.
"""
import asyncio
import hashlib
import json
import logging
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable, List, Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException

import content
import import_season
import news
from config import CRON_SECRET, STOCKHOLM
from database import find_db, log_change, now_utc
from notifications import PushError, send_push_notifications

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

MAX_SECONDS = 70  # For each of the four jobs, since Vercel stops everything after 300
LOCK = timedelta(minutes=10)  # A run that has not ended after this never will, for example because the server stopped
SLACK = timedelta(minutes=2)  # So that a job every half hour does not have to wait for the next tick
RETRY = timedelta(hours=1)
RETRIES = 3
KEEP_VERSIONS = 10  # Of each season
FEW = 3  # Matches. In a team or a division that is new, nobody has played more than this.


class JobError(Exception):
    """Something that did not work. The text is shown in the admin panel."""


@dataclass
class Result:
    summary: str
    details: List[str] = field(default_factory=list)
    waiting: bool = False  # Somebody has to approve it


@dataclass(frozen=True)
class Job:
    key: str  # Also its address in the panel
    name: str
    description: str
    run: Callable[..., Awaitable[Result]]  # Gets the database and what we remember about the job
    schedule: dict  # {"every": minutes}, {"at": "05:30"} or {"at": "05:30", "weekday": 0} for Mondays
    can_ask: bool = False  # Can wait for an approval every time


def number(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def next_time(schedule: dict, after: datetime) -> datetime:
    """The times in a schedule are in Swedish time, also when the clocks change"""
    if "every" in schedule:
        return after + timedelta(minutes=schedule["every"])
    hour, minute = map(int, schedule["at"].split(":"))
    today = after.astimezone(STOCKHOLM).date()
    for day in (today + timedelta(days=n) for n in range(8)):
        moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=STOCKHOLM)
        if moment > after and day.weekday() == schedule.get("weekday", day.weekday()):
            return moment.astimezone(timezone.utc)
    raise ValueError(f"Bad schedule: {schedule}")


# --- Changes that somebody has to look at ---

async def ask(db, results: dict, reasons: List[str]):
    """Put a season among the approvals. It takes the place of an older one that nobody has answered."""
    same = {"season": results["season"], "status": "waiting", "fingerprint": fingerprint(results)}
    if await db["approvals"].find_one(same):
        return
    await db["approvals"].delete_many({"season": results["season"], "status": "waiting"})
    await db["approvals"].insert_one(
        {"_id": secrets.token_hex(8), **same, "results": results, "reasons": reasons, "created_at": now_utc()}
    )


async def decide(db, approval_id: str, yes: bool, by: str) -> Optional[dict]:
    """None if somebody else was faster, or if there is a newer question"""
    approval = await db["approvals"].find_one_and_update(
        {"_id": approval_id, "status": "waiting"},
        {"$set": {"status": "yes" if yes else "no", "decided_at": now_utc(), "decided_by": by}},
    )
    if approval and yes:
        await publish_season(db, correct(approval["results"]), by, "ändringen är godkänd")
    elif approval:
        await log_change(db, by, f"Tabellerna för {approval['season']}: nej till ändringen")
    return approval


async def undo(db, version_id: str, by: str) -> Optional[dict]:
    """Go back to an old version. What it takes the place of is not shown again until Wikipedia has changed."""
    version = await db["season_versions"].find_one({"_id": version_id})
    if version:
        now, replaced = now_utc(), only_results(content.current.results[version["season"]])
        await db["approvals"].insert_one({
            "_id": secrets.token_hex(8), "season": version["season"], "status": "no", "results": replaced,
            "fingerprint": fingerprint(replaced), "reasons": ["Ångrad i efterhand"],
            "created_at": now, "decided_at": now, "decided_by": by,
        })
        await publish_season(db, correct(version["results"]), by, "en äldre version är tillbaka")
    return version


def fingerprint(results: dict) -> str:
    """The same for the same results. The counties do not count."""
    teams = [{**team, "county": ""} for team in results["teams"]]
    return hashlib.sha256(json.dumps([teams, results["scorers"]], sort_keys=True).encode()).hexdigest()


def only_results(season: dict) -> dict:
    """Without what the database has added"""
    return {key: season[key] for key in ("season", "source", "teams", "scorers")}


async def save_season(db, results: dict, by: str):
    season = {"_id": results["season"], **only_results(results), "updated_at": now_utc(), "updated_by": by}
    await db["seasons"].replace_one({"_id": season["_id"]}, season, upsert=True)
    await content.content_changed(db)


async def publish_season(db, results: dict, by: str, what: str):
    """Show these results, and keep the old ones so that it can be undone. "what" is for the list of changes."""
    season = results["season"]
    if season in content.current.results:
        await db["season_versions"].insert_one({
            "_id": secrets.token_hex(8), "season": season, "results": only_results(content.current.results[season]),
            "replaced_at": now_utc(), "replaced_by": by, "what": what,
        })
        versions = db["season_versions"].find({"season": season}, {"_id": 1}).sort("replaced_at", -1)
        too_many = [version["_id"] for version in (await versions.to_list())[KEEP_VERSIONS:]]
        await db["season_versions"].delete_many({"_id": {"$in": too_many}})
    await save_season(db, results, by)
    await log_change(db, by, f"Tabellerna för {season}: {what}")


# --- The tables ---

def played(team: dict) -> int:
    return team["wins"] + team["draws"] + team["losses"]


def by_name(results: Optional[dict]) -> dict[str, dict]:
    return {team["team_name"]: team for team in results["teams"]} if results else {}


def reasons_to_ask(old: Optional[dict], new: dict) -> List[str]:
    """What an ordinary round of matches never does to the tables"""
    before, after = by_name(old), by_name(new)
    most_played = {}  # In each division that we already have
    for team in before.values():
        most_played[team["division"]] = max(played(team), most_played.get(team["division"], 0))

    reasons = []
    gone = [name for name in before if name not in after]
    if gone:
        reasons.append(f"Borta ur tabellen: {', '.join(gone)}")
    for division in dict.fromkeys(team["division"] for team in new["teams"]):
        added = [name for name, team in after.items() if name not in before and team["division"] == division]
        matches = max([played(after[name]) for name in added], default=0)
        if division not in most_played and matches > FEW:
            reasons.append(f"{division} är ny, men där finns lag som redan har spelat {matches} matcher")
        elif added and most_played.get(division, 0) > FEW:
            reasons.append(f"Nya i tabellen: {', '.join(added)}")
    for name, team in after.items():
        matches = number(played(team), "match", "matcher")
        if name in before and played(team) < played(before[name]):
            reasons.append(f"{name} har spelat {matches}, förut {played(before[name])}")
        deducted = before.get(name, {}).get("deducted", 0)
        if team.get("deducted", 0) != deducted:
            reasons.append(f"Poängavdraget för {name} är {team.get('deducted', 0)}, förut {deducted}")

    with_scorers = {player["division"] for player in new["scorers"]}
    for division in sorted({player["division"] for player in old["scorers"]} - with_scorers if old else []):
        reasons.append(f"Skytteligan för {division} är tom")
    for player in new["scorers"]:
        clubs = [after[name] for name in player["team_name"].split("/") if name in after]
        if clubs and player["goals"] > sum(team["goals_for"] for team in clubs):
            reasons.append(f"{player['player_name']} har fler mål än hela {player['team_name']}")
    return reasons


def describe_change(old: Optional[dict], new: dict) -> str:
    matches = sum(map(played, new["teams"])) // 2
    if old is None:
        matches = number(matches, "match", "matcher")
        return f"Säsongen {new['season']} är upplagd med {len(new['teams'])} lag och {matches}."
    old_divisions = {team["division"] for team in old["teams"]}
    sentences = [f"{division} är upplagd." for division in dict.fromkeys(team["division"] for team in new["teams"])
                 if division not in old_divisions]
    before = by_name(old)
    teams = [name for name, team in by_name(new).items() if name in before and played(team) > played(before[name])]
    if teams:
        matches -= sum(map(played, old["teams"])) // 2
        goals = sum(team["goals_for"] for team in new["teams"]) - sum(team["goals_for"] for team in old["teams"])
        matches = number(matches, "match", "matcher")
        sentences.append(f"{len(teams)} lag har spelat. {matches} och {goals} mål är nya.")
    return " ".join(sentences) or "Några siffror är rättade, men ingen ny match är spelad."


def correct(results: dict) -> dict:
    """A team keeps the name and the county that it was given in the panel, whatever Wikipedia says"""
    ours = {team["wikipedia"]: team for team in content.current.settings.get("teams", [])}

    def our_name(name: str) -> str:
        return ours[name]["name"] if name in ours else name

    return {
        **results,
        "teams": [{**team, "team_name": our_name(team["team_name"]),
                   "county": ours.get(team["team_name"], team)["county"]} for team in results["teams"]],
        "scorers": [{**player, "team_name": "/".join(map(our_name, player["team_name"].split("/")))}
                    for player in results["scorers"]],
    }


async def move_followers(db, old_id: str, new_id: str):
    """The id follows the name of a team, and so do those who follow the team"""
    if old_id == new_id:
        return
    for collection, field in (("users", "followed_teams"), ("push_tokens", "team_ids")):
        followers = {field: old_id}
        await db[collection].update_many(followers, {"$addToSet": {field: new_id}})
        await db[collection].update_many(followers, {"$pull": {field: old_id}})


async def edit_team(db, season: int, old_name: str, name: str, county: str, by: str):
    """Correct a team in this season, and remember it for the next time the tables are fetched"""
    teams = content.current.settings.get("teams", [])
    spellings = [team["wikipedia"] for team in teams if team["name"] == old_name]  # More than one if teams were merged
    if not spellings or old_name not in {team["wikipedia"] for team in teams}:
        spellings.append(old_name)
    corrected = [{"wikipedia": spelling, "name": name, "county": county} for spelling in spellings]
    others = [team for team in teams if team["wikipedia"] not in spellings]
    await db["settings"].update_one({"_id": "site"}, {"$set": {"teams": others + corrected}}, upsert=True)
    await content.refresh(db)
    await move_followers(db, content.make_team_id(old_name), content.make_team_id(name))

    def new_name(clubs: str) -> str:  # A player can have two
        return "/".join(name if club == old_name else club for club in clubs.split("/"))

    results = content.current.results[season]
    await save_season(db, {
        **results,
        "teams": [{**team, "team_name": name, "county": county} if team["team_name"] == old_name else team
                  for team in results["teams"]],
        "scorers": [{**player, "team_name": new_name(player["team_name"])} for player in results["scorers"]],
    }, by)
    await log_change(db, by, f"{old_name} i tabellerna för {season}: heter {name}, {county}")


async def update_tables(db, state: dict) -> Result:
    season = now_utc().astimezone(STOCKHOLM).year
    old = content.current.results.get(season)
    old_divisions = {team["division"] for team in old["teams"]} if old else set()
    try:
        pages = await import_season.fetch_season(season)
    except httpx.HTTPError as e:
        logger.warning(f"Wikipedia failed: {e!r}")
        raise JobError("Wikipedia svarar inte. De gamla tabellerna ligger kvar.")
    except import_season.PageError as e:
        raise JobError(f"{e} De gamla tabellerna ligger kvar.")

    # A division that cannot be read keeps its old numbers. The others are updated.
    divisions, problems = {}, []
    for division in import_season.PAGES:
        try:
            if division in pages:
                divisions[division] = import_season.read_division(division, pages[division])
                continue
            if division in old_divisions:
                problems.append(f"{division}: Sidan finns inte längre.")
        except import_season.NoTable as e:
            if division in old_divisions:  # Otherwise somebody has begun to write about the new season
                problems.append(f"{division}: {e}")
        except import_season.PageError as e:
            problems.append(f"{division}: {e}")
        if division in old_divisions:
            divisions[division] = tuple(
                [entry for entry in old[kind] if entry["division"] == division] for kind in ("teams", "scorers")
            )
    if not divisions and not problems:
        return Result(f"Säsongen {season} finns inte på Wikipedia än. Tabellen för {content.default_season()} visas.")
    if not divisions:
        raise JobError(" ".join([f"Säsongen {season} går inte att läsa.", *problems]))

    counties = import_season.known_counties([content.current.results[year] for year in sorted(content.current.results)])
    new = correct(import_season.build_season(season, divisions, counties))
    result = await save_tables(db, old, new, state["ask"])
    if problems:
        raise JobError(" ".join(["De här serierna går inte att läsa just nu, så de gamla siffrorna ligger kvar.",
                                 *problems, result.summary]))
    return result


async def save_tables(db, old: Optional[dict], new: dict, always_ask: bool) -> Result:
    in_order = {"teams": lambda t: t["team_name"], "scorers": lambda p: (p["player_name"], p["team_name"])}
    if old and all(sorted(old[kind], key=key) == sorted(new[kind], key=key) for kind, key in in_order.items()):
        await db["approvals"].delete_many({"season": new["season"], "status": "waiting"})  # It is as it was again
        return Result("Inget nytt sedan förra gången.")

    if await db["approvals"].find_one({"season": new["season"], "fingerprint": fingerprint(new), "status": "no"}):
        return Result("Wikipedia har samma siffror som du sa nej till. De visas inte.")
    summary = describe_change(old, new)
    reasons = reasons_to_ask(old, new)
    if reasons or always_ask:
        await ask(db, new, reasons or [summary])
        return Result(f"Väntar på ditt ja. {summary}", reasons, waiting=True)
    await db["approvals"].delete_many({"season": new["season"], "status": "waiting"})
    await publish_season(db, new, "Automatiken", summary)
    return Result(summary)


# --- The rest ---

async def collect_news(db, state: dict) -> Result:
    sources = [source for source in news.get_sources() if source["on"]]
    if not sources:
        return Result("Alla nyhetskällor är avstängda.")
    results = await news.fetch_feeds(sources)
    now, remembered = now_utc(), {source["name"]: source for source in state.get("sources", [])}
    sources, found = [], 0
    for name, items in results.items():
        if isinstance(items, Exception):
            since = remembered.get(name, {}).get("silent_since") or now
            sources.append({"name": name, "silent_since": since, "error": repr(items)[:200]})
        else:
            found += await news.save_news(db, items)
            sources.append({"name": name, "silent_since": None, "articles": len(items)})
    await db["automations"].update_one({"_id": "nyheter"}, {"$set": {"sources": sources}})
    silent = [source["name"] for source in sources if source["silent_since"]]
    if len(silent) == len(sources):
        raise JobError("Ingen av nyhetskällorna svarar.")
    await db["settings"].update_one({"_id": "site"}, {"$set": {"news_fetched_at": now}}, upsert=True)
    return Result(f"{number(found, 'ny artikel', 'nya artiklar')}." if found else "Inga nya artiklar.",
                  [f"{name} svarar inte" for name in silent])


async def notify_followers(db, state: dict) -> Result:
    try:
        sent = await send_push_notifications(db)
    except PushError as e:
        raise JobError(f"{e}. Ett nytt försök görs om en stund.")
    if not sent["teams"]:
        return Result("Inget lag har spelat sedan sist.")
    if not sent["devices"]:
        return Result(f"{sent['teams']} lag har spelat, men ingen följer dem i appen.")
    return Result(f"{sent['teams']} lag har spelat. {number(sent['sent'], 'notis', 'notiser')} till "
                  f"{number(sent['devices'], 'telefon', 'telefoner')}.")


async def clean_up(db, state: dict) -> Result:
    now = now_utc()
    too_old = {
        "sessions": {"expires_at": {"$lt": time.time()}},
        "runs": {"started_at": {"$lt": now - timedelta(days=60)}},
        "news": {"published": {"$lt": now - timedelta(days=60)}},
        "approvals": {"decided_at": {"$lt": now - timedelta(days=365)}},
        "changes": {"at": {"$lt": now - timedelta(days=365)}},
    }
    removed = sum([(await db[name].delete_many(query)).deleted_count for name, query in too_old.items()])
    return Result(f"{number(removed, 'gammal rad är borttagen', 'gamla rader är borttagna')}."
                  if removed else "Det fanns inget att ta bort.")


JOBS = {job.key: job for job in (
    Job("tabeller", "Tabeller och skytteliga",
        "Hämtar resultaten från Wikipedia, kontrollerar att de går ihop och räknar om rankingen. Lägger upp en ny "
        "säsong när den börjar. Frågar dig om något ser konstigt ut.",
        update_tables, {"at": "05:30"}, can_ask=True),
    Job("nyheter", "Nyheter",
        "Samlar artiklar från nyhetskällorna och säger till om en källa har tystnat.",
        collect_news, {"every": 30}),
    Job("notiser", "Notiser till följare",
        "Berättar för dem som följer ett lag att det har spelat, och var i tabellen det ligger nu.",
        notify_followers, {"at": "09:00"}),
    Job("stadning", "Städning",
        "Tar bort gamla artiklar, körningar och inloggningar, så att databasen aldrig blir full.",
        clean_up, {"at": "04:00"}),
)}


# --- Running them ---

async def get_state(db, job: Job) -> dict:
    """What we remember about a job, and how it is set in the panel"""
    saved = await db["automations"].find_one({"_id": job.key}) or {}
    return {"on": True, "ask": False, "schedule": job.schedule, "failures": 0, "next_run_at": None, "last_run": None,
            "failing_since": None, "sources": [], **saved}


async def run_job(db, job: Job, by: Optional[str] = None) -> Optional[dict]:
    """Run it, and remember how it went. None if it is already running. "by" is the person who asked for it."""
    started_at = now_utc()
    automations = db["automations"]
    await automations.update_one({"_id": job.key}, {"$setOnInsert": {"failures": 0}}, upsert=True)
    if not await automations.find_one_and_update(
        {"_id": job.key, "running_until": {"$not": {"$gt": started_at}}},
        {"$set": {"running_until": started_at + LOCK}},
    ):
        return None

    state = await get_state(db, job)
    try:
        async with asyncio.timeout(MAX_SECONDS):
            result = await job.run(db, state)
        status = "waiting" if result.waiting else "ok"
    except JobError as e:
        result, status = Result(str(e)), "failed"
    except TimeoutError:
        result, status = Result("Det tog för lång tid, så jobbet avbröts."), "failed"
    except Exception as e:  # Whatever it is, the other jobs must still run and the panel must show it
        logger.exception(f"{job.key} failed")
        result, status = Result(f"Oväntat fel: {e!r}"[:300]), "failed"

    logger.info(f"{job.key}: {status}. {result.summary}")
    ended_at = now_utc()
    run = {
        "_id": secrets.token_hex(8), "job": job.key, "started_at": started_at, "ended_at": ended_at, "by": by,
        "status": status, "summary": result.summary, "details": result.details[:50],
    }
    await db["runs"].insert_one(run)
    failures = state["failures"] + 1 if status == "failed" else 0
    next_run_at = next_time(state["schedule"], ended_at)
    if 0 < failures <= RETRIES:
        next_run_at = min(next_run_at, ended_at + RETRY)
    await automations.update_one({"_id": job.key}, {"$set": {
        "running_until": ended_at, "last_run": run, "next_run_at": next_run_at, "failures": failures,
        "failing_since": (state["failing_since"] or started_at) if failures else None,
    }})
    return run


async def run_due(db) -> List[dict]:
    """Run the ones whose time has come. A job that has never been run is always due."""
    now = now_utc()
    await db["settings"].update_one({"_id": "site"}, {"$set": {"last_tick_at": now}}, upsert=True)
    await content.refresh(db)
    if content.current.settings.get("paused"):
        return []
    runs = []
    for job in JOBS.values():
        state = await get_state(db, job)
        if state["on"] and (state["next_run_at"] is None or state["next_run_at"] <= now + SLACK):
            runs.append(await run_job(db, job))
    return [run for run in runs if run]


@router.get("/cron/tick")
async def tick(authorization: str = Header(""), db=Depends(find_db)):
    """Vercel sends the secret by itself when CRON_SECRET is set"""
    if not CRON_SECRET:
        raise HTTPException(503, "CRON_SECRET är inte satt på servern")
    if not secrets.compare_digest(authorization.encode(), f"Bearer {CRON_SECRET}".encode()):
        raise HTTPException(401, "Fel eller saknad nyckel")
    if db is None:
        logger.warning("The schedule works, but the automations need the database")
        return {"runs": [], "message": "Automationerna behöver databasen, och den är inte påslagen"}
    return {"runs": [{key: run[key] for key in ("job", "status", "summary")} for run in await run_due(db)]}
