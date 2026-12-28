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

import colors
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

# Clubs with a new name. Old id -> new id, so that they keep their history and their followers.
RENAMED = {
    "ariana-fc": "afc-malmo",
    "stockholm-internazionale": "fc-stockholm",
    "team-tg": "umea-ff",
}


# --- The seasons ---

def make_team_id(name: str) -> str:
    """"Örgryte IS" becomes "orgryte-is", so that a team keeps its id from season to season."""
    ascii_name = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
    team_id = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return RENAMED.get(team_id, team_id)


def divisions_of(entries: List[dict]) -> List[str]:
    """From the top division down"""
    return [division for division in MULTIPLIERS if any(e["division"] == division for e in entries)]


def compute_season(data: dict, multipliers: dict, team_colors: dict) -> dict:
    """Work out everything that follows from the results of a season: points, ranking and weighted goals."""
    teams = []
    for team in data["teams"]:
        points = 3 * team["wins"] + team["draws"] - team.get("deducted", 0)
        multiplier = multipliers[team["division"]]
        team_id = make_team_id(team["team_name"])
        teams.append({
            **team,
            "team_id": team_id,
            "colors": colors.scarf_colors(team_colors.get(team_id)),
            "matches_played": team["wins"] + team["draws"] + team["losses"],
            "goal_difference": team["goals_for"] - team["goals_against"],
            "points": points,
            "multiplier": multiplier,
            "weighted_points": round(points * multiplier, 1),
        })
    teams.sort(key=lambda t: (-t["weighted_points"], -t["goal_difference"], -t["goals_for"], t["team_name"]))
    for rank, team in enumerate(teams, 1):
        team["rank"] = team["display_rank"] = rank

    players, by_name = [], {team["team_name"]: team for team in teams}
    for player in data["scorers"]:
        multiplier = multipliers[player["division"]]
        # A player who changed clubs has both: "Nordic United/Östers IF". The goals are for the one in this division.
        clubs = [by_name[name] for name in player["team_name"].split("/") if name in by_name]
        club = next((club for club in clubs if club["division"] == player["division"]), clubs[0] if clubs else None)
        players.append({
            "matches": None,  # Unknown, unless the file says otherwise
            **player,
            "team_id": club and club["team_id"],
            "colors": club["colors"] if club else colors.scarf_colors(None),
            "season": data["season"],
            "multiplier": multiplier,
            "weighted_goals": round(player["goals"] * multiplier, 1),
        })
    players.sort(key=lambda p: (-p["weighted_goals"], p["player_name"]))
    for i, player in enumerate(players):
        same_as_above = i > 0 and player["weighted_goals"] == players[i - 1]["weighted_goals"]
        player["rank"] = players[i - 1]["rank"] if same_as_above else i + 1

    return {"teams": teams, "players": players, "sources": data["source"]}


def add_last_rank(teams: List[dict], before: List[dict]):
    """Where each team was in the ranking a year ago. That says nothing if there were other divisions in it then, or
    before this season has started."""
    is_comparable = divisions_of(teams) == divisions_of(before) and any(team["matches_played"] for team in teams)
    ranks = {team["team_id"]: team["rank"] for team in before} if is_comparable else {}
    for team in teams:
        team["last_rank"] = ranks.get(team["team_id"])
        team["is_new"] = is_comparable and team["last_rank"] is None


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
        self.seasons = {
            season: compute_season(data, self.multipliers, self.colors) for season, data in self.results.items()
        }
        for season, data in self.seasons.items():
            add_last_rank(data["teams"], self.seasons[season - 1]["teams"] if season - 1 in self.seasons else [])

    @property
    def multipliers(self) -> dict:
        return MULTIPLIERS | self.settings.get("multipliers", {})

    @property
    def colors(self) -> dict:
        """Team id -> two colours, for the teams that have any"""
        return colors.FOUND | self.settings.get("colors", {})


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
    """Call this after every change of a season, a post, an ad, a team's colours or the weights"""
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


def default_season() -> int:
    """The latest season in which matches have been played"""
    played = [season for season in current.seasons if any(t["matches_played"] for t in get_entries("teams", season))]
    return max(played or current.seasons)


def latest_entry(team_id: str) -> Optional[tuple[int, dict]]:
    """The latest season of a team, and how it went. Not one that has not started, if there is another."""
    first_choice = default_season()
    for season in sorted(current.seasons, key=lambda season: (season <= first_choice, season), reverse=True):
        for team in get_entries("teams", season):
            if team["team_id"] == team_id:
                return season, team
    return None


def find_team_id(text: str) -> Optional[str]:
    """Which team an address is about. The old site had more or less in them: "helsingborgs-if-superettan" and
    "sleipner" instead of "ik-sleipner"."""
    known = {team["team_id"] for season in current.seasons for team in get_entries("teams", season)}
    wanted = make_team_id(text)
    words = wanted.split("-")
    for team_id in [wanted, *(make_team_id("-".join(words[:end])) for end in range(len(words) - 1, 1, -1))]:
        if team_id in known:
            return team_id
    similar = [team_id for team_id in known if f"-{wanted}" in f"-{team_id}"]
    return similar[0] if len(similar) == 1 else None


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
