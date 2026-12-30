"""
From one season to the next: when each series begins and ends, when a season is over, and the lock that comes two weeks
later.

The site changes to a new season by itself when the first result has come, see default_season in content.py. In the panel
somebody can stop that, show the season before again, and lock a season or open it.
"""
import json
from collections import defaultdict
from datetime import date, timedelta
from typing import Dict, Iterable, Optional

import content
import recognize
from config import DATA_DIR
from content import default_season, division_name, divisions_of, get_entries, in_text, series_in, series_name
from database import log_change, now_utc
from swedish import first_round, listed, local

# Season -> series -> "first" and "last": the days when its first and its last round begin, "matches": how many every team
# plays if it is something else than two against each of the others, and "source": where it says so
CALENDAR = {int(season): series for season, series in json.loads((DATA_DIR / "calendar.json").read_text("utf-8")).items()}
UNTIL_LOCKED = timedelta(days=14)  # From the last match, so that there is time to put something right
SOON = timedelta(days=30)  # Before the first match. Then visitors want to know when their team begins.
LATE = timedelta(days=3)  # After the first match, if there is no result


def today() -> date:
    return local(now_utc()).date()


async def save_setting(db, change: dict):
    await db["settings"].update_one({"_id": "site"}, change, upsert=True)
    await content.refresh(db)


# --- When the series begin and end ---

def dates_of(season: int, series: str) -> dict:
    """What somebody has said in the panel counts more than the file"""
    changed = content.current.settings.get("dates", {}).get(str(season), {})
    return CALENDAR.get(season, {}).get(series, {}) | changed.get(series, {})


def series_of(season: int) -> Dict[str, str]:
    """"Ettan Norra" -> "Division 1". A new season is expected to have the same ones as the season before."""
    return series_in(get_entries("teams", season) or get_entries("teams", season - 1))


def together(names: Iterable[str], season: int) -> str:
    """"Allsvenskan och Ettan" if it is both Ettan Norra and Ettan Södra, for the middle of a sentence"""
    groups, found = defaultdict(list), []
    for name, division in series_of(season).items():
        groups[division].append(name)
    for division, group in groups.items():
        chosen = [name for name in group if name in names]
        found += [division_name(division)] if len(chosen) == len(group) else chosen
    return listed([in_text(name) for name in found])


def first_day(season: int) -> Optional[date]:
    """The day of the first match, if we know when any of the series begins"""
    days = [day for name in series_of(season) if (day := dates_of(season, name).get("first"))]
    return date.fromisoformat(min(days)) if days else None


def last_day(season: int) -> Optional[date]:
    """The last one that we know about"""
    days = [day for name in series_of(season) if (day := dates_of(season, name).get("last"))]
    return date.fromisoformat(max(days)) if days else None


def without_date(season: int) -> str:
    """"Ettan Södra och division 2": the series that have not begun, if nobody has said when they do"""
    have_begun = series_in([team for team in get_entries("teams", season) if team["rank"]])
    return together([name for name in series_of(season) if name not in have_begun and not dates_of(season, name).get("first")],
                    season)


def begins(season: int, names: Iterable[str]) -> dict:
    """The first round in any of these series: the days in words, which series it is, and the last one of the days. All
    are None if nobody has said when."""
    days = {name: day for name in names if (day := dates_of(season, name).get("first"))}
    if not days:
        return {"season": season, "days": None, "series": None, "until": None}
    first = min(days.values())
    words, until = first_round(date.fromisoformat(first))
    return {"season": season, "days": words, "until": until.isoformat(),
            "series": together([name for name, day in days.items() if day == first], season)}


def next_start(season: int) -> Optional[dict]:
    """What visitors wait for: the next season if this one is over, or the series that have not begun. None if there is
    nothing to wait for."""
    if content.current.is_over(season):
        return begins(season + 1, series_of(season + 1)) if season == max(content.current.started) else None
    have_begun = series_in([team for team in get_entries("teams", season) if team["rank"]])
    waiting = [name for name in series_of(season) if name not in have_begun]
    return begins(season, waiting) if waiting else None


def next_start_of(team: dict, season: int) -> Optional[dict]:
    """The same for one team. Until the tables of the next season are here the team can have been promoted or relegated, so
    "series" is None then. It is nothing at all if the series that it played in begins some other day than the first."""
    if not team["rank"]:
        return begins(season, [series_name(team)])
    start = next_start(season) if content.current.is_over(season) else None
    if not start:
        return None
    if after := [each for each in get_entries("teams", season + 1) if each["team_id"] == team["team_id"]]:
        return begins(season + 1, map(series_name, after))
    is_first = begins(season + 1, [series_name(team)])["days"] == start["days"]
    return {**start, "series": None} if is_first else None


async def save_dates(db, season: int, dates: Dict[str, dict], by: str) -> bool:
    """Series -> "first" and "last", which are empty if nobody knows. A day that is the same as in the file is not saved,
    so that the file can be corrected. It gives False if nothing is new."""
    in_file, changed = CALENDAR.get(season, {}), {}
    for name, days in dates.items():
        if new := {key: day for key, day in days.items() if day != in_file.get(name, {}).get(key, "")}:
            changed[name] = new
    if changed == content.current.settings.get("dates", {}).get(str(season), {}):
        return False
    await save_setting(db, {"$set": {f"dates.{season}": changed}})
    await log_change(db, by, f"Datumen för säsongen {season} är ändrade")
    return True


# --- How far it has come ---

def matches_each(season: int, series: str, teams: int) -> int:
    """How many every team plays"""
    return dates_of(season, series).get("matches") or 2 * (teams - 1)


def progress(season: int) -> Dict[str, dict]:
    """For each division: its teams, how many of them that have played, and the matches"""
    series, found = defaultdict(list), {}
    for team in get_entries("teams", season):
        series[series_name(team)].append(team["matches_played"])
    for name, division in series_of(season).items():
        so_far = found.setdefault(division, {"teams": 0, "have_begun": 0, "played": 0, "matches": 0, "is_complete": True})
        played, each_plays = series[name], matches_each(season, name, len(series[name]))
        so_far["teams"] += len(played)
        so_far["have_begun"] += sum(map(bool, played))
        so_far["played"] += sum(played) // 2
        so_far["matches"] += len(played) * each_plays // 2
        so_far["is_complete"] &= min(played) >= each_plays
    return found


def is_complete(season: int) -> bool:
    """If every team has played all its matches. It is not before the last day, since the number of matches can be wrong."""
    last = last_day(season)
    return (not last or last < today()) and recognize.has_all_divisions(season) and all(
        each["is_complete"] for each in progress(season).values())


def is_late_to_begin(season: int) -> bool:
    """The first match has been played, but there is no result"""
    day = first_day(season)
    return season not in content.current.started and bool(day) and today() - day >= LATE


def is_late_to_end(season: int) -> bool:
    """It was a week since the last day, but some of the matches are missing"""
    day = last_day(season)
    return (not content.current.is_over(season) and bool(day) and today() - day >= content.A_WEEK
            and not is_complete(season))


# --- The lock ---

async def save_state(db, season: int, **state):
    """What we remember about a season, except for the results"""
    results = {key: value for key, value in content.current.results[season].items() if key not in {"_id", *state}}
    await db["seasons"].update_one({"_id": season}, {"$set": state, "$setOnInsert": results}, upsert=True)
    await content.content_changed(db)


def lock_day(season: int) -> Optional[date]:
    """When it locks itself. None if it is not over, or if somebody has said something else."""
    data = content.current.results.get(season, {})
    if "is_locked" in data or not content.current.is_over(season):
        return None
    return date.fromisoformat(data["over_on"]) + UNTIL_LOCKED if "over_on" in data else today()


async def lock(db, season: int, by: str):
    """From now on nothing changes its numbers, and it keeps the weights that it has"""
    weights = content.current.multipliers_for(season)
    own = {division: weights[division] for division in divisions_of(get_entries("teams", season))}
    await save_state(db, season, is_locked=True, weights=own)
    await log_change(db, by, f"Säsongen {season} är låst med sina vikter")


async def keep_open(db, season: int, by: str):
    """Until somebody locks it. If it has been locked it still has the weights from then."""
    was_locked = content.current.is_locked(season)
    await save_state(db, season, is_locked=False)
    await log_change(db, by, f"Säsongen {season} är upplåst" if was_locked else f"Säsongen {season} låses inte av sig själv")


async def has_question(db, season: int) -> bool:
    """New tables wait for an answer, and a lock would stop them"""
    return bool(await db["approvals"].find_one({"season": season, "status": "waiting"}, {"_id": 1}))


async def end_seasons(db):
    """Every morning, when the tables have been updated"""
    for season in sorted(content.current.results):
        if not content.current.is_over(season) and is_complete(season):
            await save_state(db, season, over_on=(today() - timedelta(days=1)).isoformat())
            await log_change(db, "Automatiken", f"Säsongen {season} är slut. Alla matcher är spelade.")
        day = lock_day(season)
        if day and day <= today() and not await has_question(db, season):
            await lock(db, season, "Automatiken")


# --- Which season the site shows first ---

def held_back() -> Optional[int]:
    """The season that has begun, although somebody has chosen to show the one before"""
    latest = max(content.current.started, default=0)
    return latest if latest > default_season() else None


async def stay_on(db, season: int, by: str):
    """Show this one until somebody says something else"""
    is_shown = season == default_season()
    await save_setting(db, {"$set": {"stay_on": season}})
    await log_change(db, by, f"Sajten byter inte till {season + 1} av sig själv" if is_shown else f"Sajten visar {season} igen")


async def follow(db, by: str):
    """Show the latest one that has begun, and the next one as soon as it does"""
    before = default_season()
    await save_setting(db, {"$unset": {"stay_on": ""}})
    if default_season() == before:
        await log_change(db, by, f"Sajten byter till {before + 1} av sig själv")
    else:
        await remember_change(db, by)


async def remember_change(db, by: str):
    """The site has begun to show another season"""
    season = default_season()
    await save_setting(db, {"$set": {"changed_to": {"season": season, "at": now_utc(), "by": by}}})
    await log_change(db, by, f"Sajten visar säsongen {season}")
