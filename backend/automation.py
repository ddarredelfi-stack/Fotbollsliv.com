"""
What the site does by itself. Vercel calls /api/cron/tick every ten minutes (see vercel.json), which runs the
automations whose time has come. In the admin panel they can be turned off, get another schedule and be run at once.
"""
import asyncio
import gzip
import hashlib
import json
import logging
import secrets
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Awaitable, Callable, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException

import content
import google_api
import google_numbers
import import_season
import news
import recognize
import season_change
import social_queue
from config import CRON_SECRET
from database import find_db, log_change, now_utc
from notifications import PushError, send_push_notifications
from swedish import MONTHS, capital, in_words, local, next_time, number

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

MAX_SECONDS = 40  # For each of the seven jobs, since Vercel stops everything after 300
LOCK = timedelta(minutes=10)  # A run that has not ended after this never will, for example because the server stopped
SLACK = timedelta(minutes=2)  # So that a job every half hour does not have to wait for the next tick
RETRY = timedelta(hours=1)
RETRIES = 3
KEEP_VERSIONS = 10  # Of each season
KEEP_BACKUPS = 7
FEW = 3  # Matches. In a team or a division that is new, nobody has played more than this.
NUMBERS = ("division", "league_group", "wins", "draws", "losses", "goals_for", "goals_against")  # Of a team


class JobError(Exception):
    """Something that did not work. The text is shown in the admin panel."""


class SeasonLocked(JobError):
    """Somebody wants to change the numbers of a season that is locked"""


@dataclass
class Result:
    summary: str
    details: List[str] = field(default_factory=list)
    waiting: bool = False  # Somebody has to approve it
    is_quiet: bool = False  # Nothing has happened, so it does not have to be in the list of runs
    goes_on: bool = False  # There is more to do, so it is run at the next tick too


@dataclass(frozen=True)
class Job:
    key: str  # Also its address in the panel
    name: str
    description: str
    run: Callable[..., Awaitable[Result]]  # Gets the database and what we remember about the job
    schedule: dict  # {"every": minutes}, {"at": "05:30"} or {"at": "05:30", "weekday": 0} for Mondays
    can_ask: bool = False  # Can wait for an approval every time
    asks: bool = False  # It does that until somebody has chosen something else


# --- Changes that somebody has to look at ---

async def ask(db, results: dict, reasons: List[str]):
    """Put a season among the approvals. It takes the place of an older one that nobody has answered."""
    same = {"season": results["season"], "status": "waiting", "fingerprint": fingerprint(results)}
    if await db["approvals"].find_one(same):
        return
    await db["approvals"].delete_many({"season": results["season"], "status": "waiting"})
    await db["approvals"].insert_one(
        {"_id": secrets.token_hex(8), **same, "title": f"Stämmer de nya tabellerna för {results['season']}?",
         "results": results, "reasons": reasons, "created_at": now_utc()}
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
    """Go back to an old version. What it takes the place of is not shown again until the source has changed."""
    version = await db["season_versions"].find_one({"_id": version_id})
    if version:
        now, replaced = now_utc(), only_results(content.current.results[version["season"]])
        check_lock(replaced, version["results"])
        await db["approvals"].insert_one({
            "_id": secrets.token_hex(8), "season": version["season"], "status": "no", "results": replaced,
            "fingerprint": fingerprint(replaced), "is_undone": True, "created_at": now, "decided_at": now,
            "decided_by": by,
        })
        wrong = {"season": version["season"], "day": {"$gte": str(local(version["replaced_at"]).date())}}
        await db["snapshots"].delete_many(wrong)  # Otherwise the arrows would start from there in a week
        await publish_season(db, correct(version["results"]), by, "en äldre version är tillbaka")
    return version


def fingerprint(results: dict) -> str:
    """The same for the same results. The counties do not count."""
    teams = [{**team, "county": ""} for team in results["teams"]]
    return hashlib.sha256(json.dumps([teams, results["scorers"]], sort_keys=True).encode()).hexdigest()


def check_lock(old: dict, new: dict):
    """A club can still get another name in a season that is locked"""
    def without_names(results: dict) -> dict:
        return {kind: [{**each, "team_name": ""} for each in results[kind]] for kind in ("teams", "scorers")}

    season = old["season"]
    if content.current.is_locked(season) and fingerprint(without_names(old)) != fingerprint(without_names(new)):
        raise SeasonLocked(f"Säsongen {season} är låst. Lås upp den under Tabeller om något ska ändras.")


def only_results(season: dict) -> dict:
    """Without what the database has added"""
    return {key: season[key] for key in ("season", "source", "teams", "scorers")}


async def save_season(db, results: dict, by: str, what: str):
    """What season_change.py remembers about the season stays there"""
    season, old = results["season"], content.current.results.get(results["season"], {})
    changes = {"$set": {**only_results(results), "updated_at": now_utc(), "updated_by": by, "what": what}}
    if state := {key: old[key] for key in content.SEASON_STATE if key in old}:
        changes["$setOnInsert"] = state
    await db["seasons"].update_one({"_id": season}, changes, upsert=True)
    await content.content_changed(db)


async def save_snapshot(db, results: dict):
    """How the tables are today, for the arrows in a week. When a season is over they are about the year instead."""
    season, day = results["season"], str(season_change.today())
    if not content.current.is_over(season):
        snapshot = {"_id": f"{season}:{day}", "season": season, "day": day, "teams": content.snapshot_of(results)}
        await db["snapshots"].replace_one({"_id": snapshot["_id"]}, snapshot, upsert=True)


async def publish_season(db, results: dict, by: str, what: str):
    """Show these results, and keep the old ones so that it can be undone. "what" is for the list of changes."""
    season, known, compared = results["season"], content.current.ids, recognize.compared_season()
    shown, is_new = content.default_season(), season not in content.current.results
    if not is_new:
        old = content.current.results[season]
        check_lock(old, results)
        await db["season_versions"].insert_one({
            "_id": secrets.token_hex(8), "season": season, "results": only_results(old), "replaced_at": now_utc(),
            **{key: old.get(key) for key in ("updated_at", "updated_by", "what")},  # How this version was made
        })
        versions = db["season_versions"].find({"season": season}, {"_id": 1}).sort("replaced_at", -1)
        too_many = [version["_id"] for version in (await versions.to_list())[KEEP_VERSIONS:]]
        await db["season_versions"].delete_many({"_id": {"$in": too_many}})
    await save_season(db, results, by, what)
    await save_snapshot(db, results)
    if is_new:
        teams = content.get_entries("teams", season)
        found = sum(team["team_id"] in known for team in teams)
        what = f"Säsongen {season} är upplagd. {found} av {len(teams)} lag kändes igen på namnet."
    await log_change(db, by, what if is_new else f"Tabellerna för {season}: {what}")
    if compared != season and recognize.compared_season() == season and (gone := recognize.gone_teams(season)[0]):
        out = f"{capital(in_words(len(gone), 'ett'))} lag åkte ur {gone[0]['division'].lower()}."
        await log_change(db, "Automatiken", f"{out} {'Lagets sida' if len(gone) == 1 else 'Deras sidor'} ligger kvar.")
    if content.default_season() != shown:
        await season_change.remember_change(db, by)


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


def names_in(results: dict) -> set[str]:
    """Every team that is written there, also the ones that only have a player in the list of top scorers"""
    return {team["team_name"] for team in results["teams"]} | {
        name for player in results["scorers"] for name in player["team_name"].split("/")
    }


def names_of_spellings() -> Dict[str, str]:
    return {each["spelling"]: each["name"] for each in content.current.settings.get("spellings", [])}


def change_names(results: dict, names: Dict[str, str]) -> dict:
    return {
        **results,
        "teams": [{**team, "team_name": names.get(team["team_name"], team["team_name"])} for team in results["teams"]],
        "scorers": [{**player, "team_name": "/".join(names.get(name, name) for name in player["team_name"].split("/"))}
                    for player in results["scorers"]],
    }


def correct(results: dict, old: Optional[dict] = None) -> dict:
    """The sources do not always write a team in the same way. Here they get the name that somebody has chosen. A club that
    is called by another one of its names than in the old results for the season keeps the one that it had there."""
    results = change_names(results, names_of_spellings())
    before, after = by_name(old), by_name(results)
    gone = {content.make_team_id(name): name for name in before if name not in after}
    added = {name: content.make_team_id(name) for name in after if name not in before}
    return change_names(results, {name: gone[club] for name, club in added.items() if club in gone})


def recognise(old: Optional[dict], new: dict) -> Dict[str, str]:
    """The names that the source has begun to write in another way, and what they were before. One name is gone and another
    one is new, in the same series and with exactly the same numbers. After a few matches that is no coincidence."""
    before, after = by_name(old), by_name(new)
    same = defaultdict(lambda: ([], []))
    for team in [*before.values(), *after.values()]:
        name = team["team_name"]
        if played(team) > FEW and (name in before) != (name in after):
            same[tuple(team[key] for key in NUMBERS)][name in after].append(name)
    return {
        added[0]: gone[0] for gone, added in same.values() if len(gone) == len(added) == 1
        and content.make_team_id(added[0]) not in content.current.ids
    }


async def remember_names(db, found: Dict[str, str]):
    """The next time the source writes them like that, we know who they are"""
    spellings = [{"spelling": spelling, "name": name, "by_numbers": True} for spelling, name in found.items()]
    await db["settings"].update_one({"_id": "site"}, {"$push": {"spellings": {"$each": spellings}}}, upsert=True)
    await content.content_changed(db)
    for spelling, name in found.items():
        await log_change(db, "Automatiken", f"{spelling} räknas som {name}, som hade samma siffror")


async def move_followers(db, old_id: str, new_id: str):
    """The id follows the name of a team, and so do those who follow the team"""
    if old_id == new_id:
        return
    for collection, field in (("users", "followed_teams"), ("push_tokens", "team_ids")):
        followers = {field: old_id}
        await db[collection].update_many(followers, {"$addToSet": {field: new_id}})
        await db[collection].update_many(followers, {"$pull": {field: old_id}})


def seasons_with_both(one: str, other: str) -> List[int]:
    """Two names in the same table are two teams"""
    return [season for season, results in content.current.results.items() if {one, other} <= set(by_name(results))]


def point_at(old_id: str, new_id: str) -> dict:
    """What to change where somebody has said that another team belongs to the one with the old id"""
    settings = content.current.settings
    links = {f"links.{key}.new": new_id for key, link in settings.get("links", {}).items()
             if link and link["kind"] == "merged" and link["new"] == old_id}
    return links | {f"facts.{team_id}.second_team_of": new_id for team_id, facts in settings.get("facts", {}).items()
                    if facts.get("second_team_of") == old_id and team_id not in (old_id, new_id)}


async def same_team(db, spelling: str, name: str, by: str):
    """"spelling" is another way to write "name". It is changed in every season, and the next time the tables are
    fetched. Both are names in the results. What the team is called on the site is one of the facts about it."""
    saved = content.current.settings.get("spellings", [])
    others = [{**each, "name": name if each["name"] == spelling else each["name"]}
              for each in saved if each["spelling"] not in (spelling, name)]
    old_id, new_id = content.make_team_id(spelling), content.make_team_id(name)
    changes = {"$set": {"spellings": [*others, {"spelling": spelling, "name": name}]}}
    if old_id != new_id:
        changes["$unset"] = {f"facts.{old_id}": ""}
        changes["$set"] |= point_at(old_id, new_id)
    await db["settings"].update_one({"_id": "site"}, changes, upsert=True)
    await content.content_changed(db)
    for season, results in sorted(content.current.results.items()):
        if spelling in names_in(results):
            await publish_season(db, correct(results), by, f"{spelling} räknas som {name}")
    await move_followers(db, old_id, new_id)
    await social_queue.move_team(db, old_id, new_id)


async def forget_spelling(db, spelling: str, by: str):
    """What is already in the tables stays there"""
    await db["settings"].update_one({"_id": "site"}, {"$pull": {"spellings": {"spelling": spelling}}})
    await content.content_changed(db)
    await log_change(db, by, f"Namnet {spelling} hör inte längre till ett annat lag")


async def add_result(db, day: date, home: str, away: str, home_goals: int, away_goals: int, by: str):
    """A match that no source has. It is added to what the two teams have already. "home" and "away" are ids."""
    goals = {home: (home_goals, away_goals), away: (away_goals, home_goals)}

    def after(team: dict) -> dict:
        team_id = content.current.seasons[day.year]["ids"][team["team_name"]]
        if team_id not in goals:
            return team
        scored, conceded = goals[team_id]
        outcome = "wins" if scored > conceded else "losses" if scored < conceded else "draws"
        return {**team, outcome: team[outcome] + 1, "goals_for": team["goals_for"] + scored,
                "goals_against": team["goals_against"] + conceded}

    results = content.current.results[day.year]
    names = {team["team_id"]: team["team_name"] for team in content.get_entries("teams", day.year)}
    await publish_season(db, {**results, "teams": [after(team) for team in results["teams"]]}, by,
                         f"{names[home]} mot {names[away]} den {day.day} {MONTHS[day.month - 1]}, "
                         f"{home_goals}–{away_goals}, är inskrivet för hand")


def has_source(season: int) -> bool:
    """If there is somewhere to get the results from. There is no code yet for the source that takes over."""
    return season <= import_season.LAST_SEASON


def lacks_source() -> bool:
    return not has_source(season_to_fetch())


def season_to_fetch() -> int:
    """The one of this year, or the next one if that is locked"""
    year = local(now_utc()).year
    return year + 1 if content.current.is_locked(year) else year


async def update_tables(db, state: dict) -> Result:
    """The seasons and the teams are looked at too, also when there is a division that cannot be read, or no source at all"""
    try:
        result, problem = await fetch_tables(db, state), None
    except JobError as e:
        result, problem = None, e
    await season_change.end_seasons(db)
    await recognize.look_up(db)
    await recognize.give_club_ids(db)
    if problem:
        raise problem
    return result


async def fetch_tables(db, state: dict) -> Result:
    season = season_to_fetch()
    if not has_source(season):
        return Result(f"Ingen källa är kopplad för säsongen {season}. Tabellen för {content.default_season()} visas.")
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

    new = correct(import_season.build_season(season, divisions), old)
    if found := recognise(old, new):
        await remember_names(db, found)
        new = correct(new)
    import_season.add_counties(new, [content.current.results[year] for year in sorted(content.current.results)])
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


async def send_posts(db, state: dict) -> Result:
    done = await social_queue.run(db, state)
    return Result(" ".join(done) or "Inget att skicka.", is_quiet=not done)


async def ask_google(db, state: dict) -> Result:
    if problem := google_api.problem_with_key():
        return Result(f"Google är inte kopplat än. {problem}", is_quiet=True)
    found = await google_numbers.fetch(db)
    if found.problems:
        raise JobError(" ".join(filter(None, [*found.problems, found.summary()])))
    if not found.summary():
        return Result("Google släpper inte in panelen än.", is_quiet=True)
    return Result(found.summary(), found.details, goes_on=found.goes_on)


async def write_backup(db) -> bytes:
    """What nobody can fetch again. The files in data/seasons are included, so that everything is in one place."""
    settings = await db["settings"].find_one({"_id": "site"}) or {}
    settings.pop("used_setup_codes", None)
    text = json.dumps({
        "saved_at": now_utc(), "posts": content.current.posts, "ads": content.current.ads, "settings": settings,
        "automations": await db["automations"].find({}).to_list(),
        "social_posts": await db["social_posts"].find({}).to_list(),
        "seasons": [content.current.results[season] for season in sorted(content.current.results)],
        "snapshots": await db["snapshots"].find({}).sort("_id", 1).to_list(),
        "google_weeks": await db["google_weeks"].find({}).sort("_id", 1).to_list(),
    }, ensure_ascii=False, default=str)
    return text.encode()


async def save_backup(db, state: dict) -> Result:
    await db["backups"].insert_one(
        {"_id": secrets.token_hex(8), "saved_at": now_utc(), "data": gzip.compress(await write_backup(db))}
    )
    saved = await db["backups"].find({}, {"_id": 1}).sort("saved_at", -1).to_list()
    await db["backups"].delete_many({"_id": {"$in": [backup["_id"] for backup in saved[KEEP_BACKUPS:]]}})
    return Result("Kopian är sparad.")


async def clean_up(db, state: dict) -> Result:
    now = now_utc()
    too_old = {
        "sessions": {"expires_at": {"$lt": time.time()}},
        "runs": {"started_at": {"$lt": now - timedelta(days=60)}},
        "news": {"published": {"$lt": now - timedelta(days=60)}},
        "approvals": {"decided_at": {"$lt": now - timedelta(days=365)}},
        "changes": {"at": {"$lt": now - timedelta(days=365)}},
        "social_posts": {"status": "skipped", "send_at": {"$lt": now - timedelta(days=60)}},
    }
    removed = sum([(await db[name].delete_many(query)).deleted_count for name, query in too_old.items()])
    return Result(f"{number(removed, 'gammal rad är borttagen', 'gamla rader är borttagna')}."
                  if removed else "Det fanns inget att ta bort.")


JOBS = {job.key: job for job in (
    Job("tabeller", "Tabeller och skytteliga",
        "Hämtar resultaten, kontrollerar att de går ihop och räknar om platserna. Lägger upp en ny säsong när den "
        "börjar och låser den två veckor efter sista matchen. Frågar dig om något ser konstigt ut.",
        update_tables, {"at": "05:30"}, can_ask=True),
    Job("nyheter", "Nyheter",
        "Samlar artiklar från nyhetskällorna och säger till om en källa har tystnat.",
        collect_news, {"every": 30}),
    Job("notiser", "Notiser till följare",
        "Berättar för dem som följer ett lag att det har spelat, och var i tabellen det ligger nu.",
        notify_followers, {"at": "09:00"}),
    Job("inlagg", "Inlägg till Instagram och X",
        "Gör bilden och texten när något händer i tabellen och skickar på den tid du har valt. Skickar aldrig samma "
        "inlägg två gånger på egen hand.",
        send_posts, {"every": 10}, can_ask=True, asks=True),
    Job("google", "Google",
        "Frågar Google varje morgon vad folk söker på, hur sajten används och vilka sidor som finns med. Sparar sökningarna "
        "vecka för vecka och säger till om en sida försvinner.",
        ask_google, {"at": "06:10"}),
    Job("kopia", "Säkerhetskopia",
        "Sparar en kopia av tabeller, texter och inställningar varje natt.",
        save_backup, {"at": "03:30"}),
    Job("stadning", "Städning",
        "Tar bort gamla artiklar, körningar och inloggningar, så att databasen aldrig blir full.",
        clean_up, {"at": "04:00"}),
)}


# --- Running them ---

async def get_state(db, job: Job) -> dict:
    """What we remember about a job, and how it is set in the panel"""
    saved = await db["automations"].find_one({"_id": job.key}) or {}
    return {"on": True, "ask": job.asks, "schedule": job.schedule, "failures": 0, "next_run_at": None, "last_run": None,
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
    failures = state["failures"] + 1 if status == "failed" else 0
    is_known = failures > 1 and not by and result.summary == state["last_run"]["summary"]  # The list has it already
    if not (result.is_quiet or is_known):
        await db["runs"].insert_one(run)
    next_run_at = next_time(state["schedule"], ended_at)
    if 0 < failures <= RETRIES:
        next_run_at = min(next_run_at, ended_at + RETRY)
    if result.goes_on:
        next_run_at = ended_at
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
