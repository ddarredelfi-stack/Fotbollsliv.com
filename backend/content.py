"""
What visitors see: the seasons, the blog, the ads and the settings of the site.

Everything that the admin panel and the automations have changed is in the database. A season that is not there is read
from the files in data/seasons. A server notices a change within CONTENT_TTL seconds.
"""
import json
import logging
import re
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

import pymongo
from fastapi import Depends, Query
from pymongo.errors import PyMongoError

from config import DATA_DIR, STOCKHOLM
from database import find_db

logger = logging.getLogger(__name__)

CONTENT_TTL = 30

# From the top division down. The weights can be changed in the admin panel.
MULTIPLIERS = {
    "Allsvenskan": 3.0,
    "Superettan": 2.5,
    "Division 1": 2.0,
    "Division 2": 1.6,
    "Division 3": 1.3,
    "Division 4": 1.0,
    "Division 5": 0.8,
    "Division 6": 0.6,
    "Division 7": 0.4,
}


# --- The seasons ---

def make_team_id(name: str) -> str:
    """"Örgryte IS" becomes "orgryte-is", so that a team keeps its id from season to season."""
    ascii_name = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def compute_season(data: dict, multipliers: dict) -> dict:
    """Work out everything that follows from the results of a season: points, ranking and weighted goals."""
    teams = []
    for team in data["teams"]:
        points = 3 * team["wins"] + team["draws"] - team.get("deducted", 0)
        multiplier = multipliers[team["division"]]
        teams.append({
            **team,
            "team_id": make_team_id(team["team_name"]),
            "matches_played": team["wins"] + team["draws"] + team["losses"],
            "goal_difference": team["goals_for"] - team["goals_against"],
            "points": points,
            "multiplier": multiplier,
            "weighted_points": round(points * multiplier, 1),
        })
    teams.sort(key=lambda t: (-t["weighted_points"], -t["goal_difference"], -t["goals_for"], t["team_name"]))
    for rank, team in enumerate(teams, 1):
        team["rank"] = team["display_rank"] = rank

    players = []
    for player in data["scorers"]:
        multiplier = multipliers[player["division"]]
        players.append({
            "matches": None,  # Unknown, unless the file says otherwise
            **player,
            "season": data["season"],
            "multiplier": multiplier,
            "weighted_goals": round(player["goals"] * multiplier, 1),
        })
    players.sort(key=lambda p: (-p["weighted_goals"], p["player_name"]))
    for i, player in enumerate(players):
        same_as_above = i > 0 and player["weighted_goals"] == players[i - 1]["weighted_goals"]
        player["rank"] = players[i - 1]["rank"] if same_as_above else i + 1

    return {"teams": teams, "players": players, "sources": data["source"]}


# --- Everything together ---

@dataclass
class Content:
    """It is replaced as a whole when something has changed, so no visitor gets half of a change"""
    results: dict[int, dict]  # Season -> the results, as in the files
    posts: List[dict] = field(default_factory=list)  # As in the database, and so are the rest
    ads: List[dict] = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    seasons: dict[int, dict] = field(init=False)  # Season -> teams and players with points and ranking

    def __post_init__(self):
        self.seasons = {season: compute_season(data, self.multipliers) for season, data in self.results.items()}

    @property
    def multipliers(self) -> dict:
        return MULTIPLIERS | self.settings.get("multipliers", {})


files = Content(
    {int(path.stem): json.loads(path.read_text("utf-8")) for path in (DATA_DIR / "seasons").glob("*.json")}
)
current = files
_checked_at = 0.0


async def refresh(db):
    """Read what has changed in the database"""
    global current
    settings = await db["settings"].find_one({"_id": "site"}) or {}
    if settings.get("content_version") == current.settings.get("content_version"):
        current.settings = settings
        return
    seasons, posts, ads = [await db[name].find({}).to_list() for name in ("seasons", "posts", "ads")]
    current = Content(files.results | {doc["_id"]: doc for doc in seasons}, posts, ads, settings)


async def content_changed(db):
    """Call this after every change of a season, a post, an ad or the weights"""
    await db["settings"].update_one({"_id": "site"}, {"$inc": {"content_version": 1}}, upsert=True)
    await refresh(db)


async def fresh_content(db=Depends(find_db)):
    """For the endpoints that show content"""
    global _checked_at
    if db is None or time.time() - _checked_at < CONTENT_TTL:
        return
    _checked_at = time.time()  # Also when it fails, so that only one visitor has to wait for a broken database
    try:
        with pymongo.timeout(3):
            await refresh(db)
    except PyMongoError as e:
        logger.error(f"Showing the content we have, since the database failed: {e!r}")


# --- What the endpoints ask for ---

def get_entries(kind: str, season: int, division: Optional[str] = None) -> List[dict]:
    """The "teams" or "players" of a season, best first. Empty for a season without results."""
    entries = current.seasons[season][kind] if season in current.seasons else []
    return [e for e in entries if not division or e["division"] == division]


def divisions_of(entries: List[dict]) -> List[str]:
    """From the top division down"""
    return [division for division in MULTIPLIERS if any(e["division"] == division for e in entries)]


def default_season() -> int:
    """The latest season in which matches have been played"""
    played = [season for season in current.seasons if any(t["matches_played"] for t in get_entries("teams", season))]
    return max(played or current.seasons)


async def season_param(season: Optional[int] = Query(None)) -> int:
    return season if season is not None else default_season()


def normalize_name(name: str) -> str:
    """"Malmö" can be written with one or two characters for the ö. Make them compare equal."""
    return unicodedata.normalize("NFC", name).lower()


def is_published(post: dict) -> bool:
    """A post can have a date in the future. It is shown when that time comes."""
    return not post["draft"] and post["published_at"] <= datetime.now(timezone.utc)


def is_shown(ad: dict) -> bool:
    today = datetime.now(STOCKHOLM).date().isoformat()
    return ad["on"] and (ad["starts_on"] or today) <= today <= (ad["ends_on"] or today)
