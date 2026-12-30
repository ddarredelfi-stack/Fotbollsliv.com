"""
What visitors see: the seasons, the blog, the ads and the settings of the site.

Everything that the admin panel and the automations have changed is in the database. A season that is not there is read
from the files in data/seasons. A server notices a change within CONTENT_TTL seconds.
"""
import hashlib
import json
import logging
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import combinations
from typing import Callable, List, Optional

import pymongo
from fastapi import Depends, Query
from pymongo.errors import PyMongoError

from clubs import FACTS, distance, make_slug, short_name, surname, teams_in
from colors import UNKNOWN, text_on, wall_behind
from config import DATA_DIR, STOCKHOLM
from database import find_db
from register import KNOWN, Register

logger = logging.getLogger(__name__)

CONTENT_TTL = 30
ENOUGH = 5  # Matches. A team that has not played more than this can be anywhere in the table.
NEARBY = 15  # Kilometres between two rivals
DRAWING = 1  # Add one when cloth.py draws the shirts in another way, so that browsers fetch them again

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

# What counts the visits. Nothing is loaded before the visitor has said yes. Can be changed in the admin panel.
MEASURING = {"ask": True, "google": "G-YF6Y4F8S4R", "meta": ""}


# --- The seasons ---

def make_team_id(name: str) -> str:
    """"Örgryte IS" is "orgryte-is" in every season. The name can also be one that the club had before."""
    return id_now(make_slug(name))


def id_now(team_id: str) -> str:
    """The id that the club has today. An address, or what somebody has saved, can be from before it changed its name."""
    return current.register.now(team_id)


def divisions_of(entries: List[dict]) -> List[str]:
    """From the top division down"""
    return [division for division in MULTIPLIERS if any(e["division"] == division for e in entries)]


def division_name(division: str) -> str:
    """What people call it"""
    return "Ettan" if division == "Division 1" else division


def series_name(team: dict) -> str:
    """"Allsvenskan", "Ettan Norra" or "Division 2 Norrland" """
    if team["division"] in ("Allsvenskan", "Superettan", "Division 1"):
        return team["league_group"]
    return f"{team['division']} {team['league_group']}"


def in_text(series: str) -> str:
    """"Division 2 Norrland" in the middle of a sentence"""
    return series.replace("Division", "division")


def shirt_address(path: str, *look) -> str:
    """Where shirts.py has the picture. A shirt that looks different has a new address, so a browser can keep it for ever."""
    return f"{path}.webp?v={hashlib.sha1(json.dumps([DRAWING, *look]).encode()).hexdigest()[:8]}"


def compute_season(data: dict, multipliers: dict, facts: dict, register: Register = Register({}, {}, {})) -> dict:
    """Work out everything that follows from the results of a season: points, ranking and weighted goals. The teams get
    their shirts too, since the number on the back is the place in the table. A team can be called something else than
    in the results. It is still the same team, since the id comes from the results. If the club has changed its name
    since then, the season has the old one."""
    by_name, season = {}, data["season"]
    for team in data["teams"]:
        points = 3 * team["wins"] + team["draws"] - team.get("deducted", 0)
        multiplier = multipliers[team["division"]]
        team_id = register.in_season(make_slug(team["team_name"]), season)
        known, then = facts.get(team_id, {}), register.name_in(team_id, season)
        if then.until:
            known = known | {"name": then.name, "short_name": then.short_name}
        name = known.get("name") or then.name or team["team_name"]
        wall = wall_behind(known.get("shirt", UNKNOWN))
        by_name[team["team_name"]] = {
            **team,
            "team_id": team_id,
            "team_name": name,
            "short_name": known.get("short_name") or then.short_name or short_name(name),
            "town": known.get("town") or None,
            "county": known.get("county") or team["county"],
            "wall": wall,  # The colour behind the shirt, and what can be read on it
            "wall_text": text_on(wall),
            "matches_played": team["wins"] + team["draws"] + team["losses"],
            "goal_difference": team["goals_for"] - team["goals_against"],
            "points": points,
            "multiplier": multiplier,
            "weighted_points": round(points * multiplier, 1),
        }
    teams = sorted(by_name.values(),
                   key=lambda t: (-t["weighted_points"], -t["goal_difference"], -t["goals_for"], t["team_name"]))
    short_names = Counter(team["short_name"] for team in teams)
    for rank, team in enumerate(teams, 1):
        team["rank"] = team["display_rank"] = rank
        if short_names[team["short_name"]] > 1:  # Umeå has three teams
            team["short_name"] = team["team_name"]
        shirt = facts.get(team["team_id"], {}).get("shirt", UNKNOWN)
        team["shirt"] = shirt_address(f"{season}/{team['team_id']}", shirt, rank, team["short_name"])

    players = []
    for player in data["scorers"]:
        multiplier = multipliers[player["division"]]
        # A player who changed clubs has both: "Nordic United/Östers IF". The goals are for the one in this division.
        names = player["team_name"].split("/")
        clubs = [by_name[name] for name in names if name in by_name]
        club = next((club for club in clubs if club["division"] == player["division"]), clubs[0] if clubs else None)
        players.append({
            "matches": None,  # Unknown, unless the file says otherwise
            **player,
            "team_name": "/".join(by_name[name]["team_name"] if name in by_name else name for name in names),
            "team_id": club and club["team_id"],
            "season": season,
            "multiplier": multiplier,
            "weighted_goals": round(player["goals"] * multiplier, 1),
        })
    players.sort(key=lambda p: (-p["weighted_goals"], p["player_name"]))
    for i, player in enumerate(players):
        same_as_above = i > 0 and player["weighted_goals"] == players[i - 1]["weighted_goals"]
        player["rank"] = players[i - 1]["rank"] if same_as_above else i + 1
        shirt = facts.get(player["team_id"], {}).get("shirt", UNKNOWN)
        player["shirt"] = shirt_address(
            f"{season}/scorers/{make_slug(f'{player["player_name"]} {player["team_name"]}')}",
            shirt, player["rank"], surname(player["player_name"]),
        )
        player["wall"] = wall_behind(shirt)
        player["wall_text"] = text_on(player["wall"])

    return {"teams": teams, "players": players, "sources": data["source"],
            "ids": {name: team["team_id"] for name, team in by_name.items()}}  # The names are the ones in the results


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
    register: Register = field(init=False)  # The clubs that have changed their names or gone into another one
    facts: dict[str, dict] = field(init=False)  # Team id -> what we know about the club, if we know something
    ids: set[str] = field(init=False)  # Of every team in every season

    def __post_init__(self):
        self.register = self.register_with({})
        changed = self.settings.get("facts", {})
        self.facts = FACTS | {team_id: FACTS.get(team_id, {}) | facts for team_id, facts in changed.items()}
        renamed = {self.register.now(team_id) for team_id in self.register.clubs}
        self.facts |= {team_id: self.known_before(team_id) | self.facts.get(team_id, {}) for team_id in renamed}
        self.seasons = {
            season: compute_season(data, self.multipliers_for(season), self.facts, self.register)
            for season, data in self.results.items()
        }
        for season, data in self.seasons.items():
            add_last_rank(data["teams"], self.seasons[season - 1]["teams"] if season - 1 in self.seasons else [])
        entries = [team for season in sorted(self.seasons) for team in self.seasons[season]["teams"]]
        self.ids = {team["team_id"] for team in entries}
        # The source of the county can have the old name of the club
        counties = {team["team_id"]: team["county"] for team in entries if team["county"]}
        for team in entries:
            if not team["county"] and team["team_id"] in renamed:
                team["county"] = counties.get(team["team_id"], "")

    def register_with(self, links: dict) -> Register:
        """As it would be with these links too"""
        return Register(
            KNOWN | self.settings.get("links", {}) | links,
            {make_slug(each["spelling"]): make_slug(each["name"]) for each in self.settings.get("spellings", [])},
            {season: {make_slug(team["team_name"]) for team in data["teams"]} for season, data in self.results.items()},
        )

    def known_before(self, team_id: str) -> dict:
        """What we know from when the club had another name, except for the name"""
        before = {}
        for name in self.register.names_of(team_id)[:-1]:
            before |= self.facts.get(name.team_id, {}) if name.team_id != team_id else {}
        return {key: value for key, value in before.items() if key not in ("name", "short_name")}

    def club_id(self, team_id: str) -> str:
        """It is the same for ever, whatever the club is called. Empty until the club has got one, see recognize.py. If two
        names have had one each before somebody said that it is the same club, the first one counts."""
        given = self.settings.get("club_ids", {})
        ids = (given.get(name.team_id) or FACTS.get(name.team_id, {}).get("club_id")
               for name in self.register.names_of(team_id))
        return min(filter(None, ids), default="")

    def multipliers_for(self, season: int) -> dict:
        """The weights can be changed for all seasons, or from one season and on: {"2027": {"Division 3": 1.2}}"""
        weights = MULTIPLIERS | self.settings.get("multipliers", {})
        for first, changed in sorted(self.settings.get("multipliers_from", {}).items()):
            if int(first) <= season:
                weights |= changed
        return weights

    @property
    def measuring(self) -> dict:
        return MEASURING | self.settings.get("measuring", {})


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
    """Call this after every change of a season, a post, an ad, a team or the weights"""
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


def latest_seasons() -> List[int]:
    """The latest one first, but one that has not started is last"""
    first_choice = default_season()
    return sorted(current.seasons, key=lambda season: (season <= first_choice, season), reverse=True)


def latest_entry(team_id: str) -> Optional[tuple[int, dict]]:
    """The latest season of a team, and how it went"""
    team_id = id_now(team_id)
    for season in latest_seasons():
        for team in get_entries("teams", season):
            if team["team_id"] == team_id:
                return season, team
    return None


def is_same_club(one: dict, other: dict) -> bool:
    """A club can have a second team in the ranking"""
    clubs = [current.facts.get(team["team_id"], {}).get("second_team_of") or team["team_id"] for team in (one, other)]
    return id_now(clubs[0]) == id_now(clubs[1])


def position_of(team: dict) -> Optional[List[float]]:
    return current.facts.get(team["team_id"], {}).get("position")


def find_rivals(teams: List[dict]) -> List[tuple[dict, dict]]:
    """Teams from different clubs that are close to each other on the map. The best one is first in each pair."""
    return [(team, other) for team, other in combinations(filter(position_of, teams), 2)
            if distance(position_of(team), position_of(other)) < NEARBY and not is_same_club(team, other)]


def find_climbers(teams: List[dict]) -> List[dict]:
    """The ones that have climbed since last year, the fastest one first"""
    climbers = [team for team in teams if team["last_rank"] and team["last_rank"] > team["rank"]]
    return sorted(climbers, key=lambda team: team["rank"] - team["last_rank"])


def brief(team: dict) -> dict:
    """What it takes to show the shirt of a team, with a link to its page"""
    return {key: team[key] for key in ("team_id", "team_name", "short_name", "rank", "shirt", "wall", "wall_text")}


def with_teams(items: List[dict], text_of: Callable[[dict], str]) -> dict:
    """Which teams in the ranking each headline or blog post is about, and what it takes to show their shirts. A post can
    have a team that somebody has chosen, which is first."""
    season = default_season()
    teams = {team["team_id"]: team for team in get_entries("teams", season)}
    names = {each["spelling"]: make_team_id(each["name"]) for each in current.settings.get("spellings", [])
             if make_team_id(each["name"]) in teams}
    names |= {name.name: team_id for team_id in teams for name in current.register.former(team_id) if name.name}
    names |= current.seasons[season]["ids"]
    names |= {name: team_id for team_id, team in teams.items() for name in (
        team["team_name"], team["short_name"], *current.facts.get(team_id, {}).get("also", [])
    )}
    found = [list(dict.fromkeys([
        *filter(teams.__contains__, [id_now(item.get("team") or "")]),
        *(team_id for line in text_of(item).split("\n") for team_id in teams_in(line, names)),
    ])) for item in items]
    mentioned = dict.fromkeys(team_id for team_ids in found for team_id in team_ids)
    return {"items": [{**item, "teams": team_ids} for item, team_ids in zip(items, found)],
            "teams": {team_id: brief(teams[team_id]) for team_id in mentioned}}


def find_team_id(text: str) -> Optional[str]:
    """Which team an address is about. The old site had more or less in them: "helsingborgs-if-superettan" and
    "sleipner" instead of "ik-sleipner"."""
    wanted = make_slug(text)
    words = wanted.split("-")
    for part in [wanted, *("-".join(words[:end]) for end in range(len(words) - 1, 1, -1))]:
        if (team_id := id_now(part)) in current.ids:
            return team_id
    similar = [team_id for team_id in current.ids if f"-{wanted}" in f"-{team_id}"]
    return similar[0] if len(similar) == 1 else None


async def season_param(season: Optional[int] = Query(None)) -> int:
    return season if season is not None else default_season()


def normalize_name(name: str) -> str:
    """"Malmö" can be written with one or two characters for the ö. Make them compare equal."""
    return unicodedata.normalize("NFC", name).lower()


def plain(text: str) -> str:
    """For searches: "malmo" finds "Malmö" too"""
    letters = unicodedata.normalize("NFD", text.lower())
    return "".join(letter for letter in letters if not unicodedata.combining(letter))


def is_published(post: dict) -> bool:
    """A post can have a date in the future. It is shown when that time comes."""
    return not post["draft"] and post["published_at"] <= datetime.now(timezone.utc)


def published_posts() -> List[dict]:
    return [post for post in current.posts if is_published(post)]


def text_of_post(post: dict) -> str:
    return "\n".join(post[key] for key in ("title", "excerpt", "content"))


def is_shown(ad: dict) -> bool:
    today = datetime.now(STOCKHOLM).date().isoformat()
    return ad["on"] and (ad["starts_on"] or today) <= today <= (ad["ends_on"] or today)
