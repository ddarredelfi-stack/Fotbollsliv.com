"""
What has happened to the teams when a new season begins: which ones are new, which ones are missing although they were not
relegated, and which of the new ones a missing team can be. Nothing is changed because of a guess here. It becomes a
question, see questions.py, and somebody answers it.
"""
import difflib
import logging
import re
import urllib.parse
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional

import httpx

import content
from clubs import FACTS, distance, make_slug, short_name
from content import divisions_of, get_entries, plain, position_of
from database import log_change
from import_season import USER_AGENT
from register import KNOWN, link_key, new_name
from swedish import capital, in_words

logger = logging.getLogger(__name__)

RELEGATED = 3  # The last ones in a series. They can be in a division that we do not have.
COMPLETE = 0.9  # A division has at least this share of the teams that it had last year
ALIKE = 0.85  # From 0 to 1. "Skiljebo" and "Skiljebo SK" are the same, but not "Luleå" and "Umeå".
QUOTE = 220  # Letters

WIKIPEDIA = "https://sv.wikipedia.org"
# What comes before the old name in an article: "FC Stockholm grundades som FC Stockholm Internazionale"
CALLED = r"(?<!\w)(?i:som|benämnd|benämnt|hette|hetat|kallad|namnet|namn|tidigare|förut)\W+(?:\w+\W+){0,3}?"


@dataclass
class Candidate:
    """A new team, and what it has in common with one that is missing"""
    team: dict
    kilometres: Optional[float]  # None if we do not know where one of them is
    is_from_same_town: bool
    has_town_in_name: bool
    likeness: float
    tip: Optional[dict] = None  # Where Wikipedia has both names

    @property
    def is_from_another_town(self) -> bool:
        return bool(self.kilometres) and not self.is_from_same_town


# --- Between two seasons ---

def has_all_divisions(season: int) -> bool:
    """The ones that there were in the season before. Those of a new season can come one by one."""
    now, before = (Counter(team["division"] for team in get_entries("teams", year)) for year in (season, season - 1))
    return bool(before) and all(now[division] >= COMPLETE * count for division, count in before.items())


def compared_season() -> Optional[int]:
    """The latest season, if it can be compared with the one before. Nobody is missing until all the divisions are there."""
    latest = max(content.current.seasons)
    return latest if has_all_divisions(latest) else None


def place_in_series(team: dict, season: int) -> tuple[int, int]:
    """Where the team came in its own series, and how many there were in it"""
    series = [each["team_id"] for each in get_entries("teams", season, team["division"])
              if each["league_group"] == team["league_group"]]
    return series.index(team["team_id"]) + 1, len(series)


def gone_teams(season: int) -> tuple[List[dict], List[dict]]:
    """The teams of the season before that are not in this one: the ones that can have been relegated, and the others"""
    before, here = get_entries("teams", season - 1), {team["team_id"] for team in get_entries("teams", season)}
    lowest, relegated, others = divisions_of(before)[-1], [], []
    for team in before:
        if team["team_id"] not in here:
            place, count = place_in_series(team, season - 1)
            (relegated if team["division"] == lowest and place > count - RELEGATED else others).append(team)
    return relegated, others


def missing_teams() -> List[dict]:
    """The ones that somebody has to say something about, as they were in the season before"""
    season = compared_season()
    return [team for team in gone_teams(season)[1]
            if not content.current.register.why_gone(team["team_id"], season)] if season else []


def new_teams(season: int) -> List[dict]:
    """The ones that have never been in a table before"""
    known = {team["team_id"] for year in content.current.seasons if year < season for team in get_entries("teams", year)}
    return [team for team in get_entries("teams", season) if team["team_id"] not in known]


def second_teams(season: int) -> List[tuple[dict, dict]]:
    """"IF Karlstad 2" and IF Karlstad: a team that somebody has said is the second one of a club, or that seems to be.
    If somebody has said that it is a club of its own, it is not here."""
    teams, facts = get_entries("teams", season), content.current.facts
    said = {team["team_id"]: facts.get(team["team_id"], {}).get("second_team_of") for team in teams}
    return [(team, club) for team in teams for club in teams if (
        team["team_name"].startswith(f"{club['team_name']} ") if said[team["team_id"]] is None
        else said[team["team_id"]] and content.id_now(said[team["team_id"]]) == club["team_id"])]


# --- What a missing team can be called now ---

def candidates(team: dict, season: int) -> List[Candidate]:
    """The new teams, the closest one first. Those that we do not know where they are come last."""
    town, tip = plain(team["town"] or ""), tip_about(team, season)

    def compared(other: dict) -> Candidate:
        places, names = (position_of(team), position_of(other)), [plain(short_name(each["team_name"])) for each in (team, other)]
        in_name = town and not other["town"] and re.search(rf"(?<!\w){re.escape(town)}s?(?!\w)", plain(other["team_name"]))
        return Candidate(
            other, distance(*places) if all(places) else None, bool(town) and plain(other["town"] or "") == town,
            bool(in_name), difflib.SequenceMatcher(None, *names).ratio(),
            tip if tip and content.id_now(tip["team"]) == other["team_id"] else None,
        )

    return sorted(map(compared, new_teams(season)), key=lambda each: (
        not each.is_from_same_town, each.kilometres is None, each.kilometres or 0, -each.likeness))


def guesses() -> Dict[str, Candidate]:
    """The id of a missing team -> the new team that it seems to be now. Not a second team, and never the same for two."""
    season, missing = compared_season(), missing_teams()
    second = {team["team_id"] for team, _ in second_teams(season)} if missing else set()
    found = {team["team_id"]: guess([each for each in candidates(team, season) if each.team["team_id"] not in second])
             for team in missing}
    times = Counter(each.team["team_id"] for each in found.values() if each)
    return {team_id: each for team_id, each in found.items() if each and times[each.team["team_id"]] == 1}


def guess(found: List[Candidate]) -> Optional[Candidate]:
    """If something says that it is one of them, and only one"""
    for could_be in (
        [each for each in found if each.tip],
        [each for each in found if each.is_from_same_town],
        [each for each in found if each.has_town_in_name],
        [each for each in found if each.likeness >= ALIKE and not each.is_from_another_town],
    ):
        if len(could_be) == 1:
            return could_be[0]
    return None


# --- What Wikipedia says ---

def tip_about(team: dict, season: int) -> Optional[dict]:
    """None if nobody has looked for it yet, and empty if there is nothing there"""
    return content.current.settings.get("tips", {}).get(link_key(team["team_id"], season))


async def look_up(db):
    """The article about a new team often says what the club was called before. That is no result, so Wikipedia is good
    enough, and it is only shown with the question. There is one request for each time that a team is missing."""
    season = compared_season()
    missing, added = (missing_teams(), new_teams(season)) if season else ([], [])
    if not added or all(tip_about(team, season) is not None for team in missing):
        return
    articles = await fetch_articles([team["team_name"] for team in added])
    if articles is not None:
        tips = {link_key(team["team_id"], season): find_tip(team, season, added, articles) for team in missing}
        await db["settings"].update_one({"_id": "site"}, {"$set": {"tips": tips}}, upsert=True)
        await content.refresh(db)


async def fetch_articles(names: List[str]) -> Optional[Dict[str, tuple[str, str]]]:
    """Name -> the title and the text, for the ones that have an article. None if it does not work today."""
    ask = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": "1",
           "format": "json", "formatversion": "2", "titles": "|".join(names[:50])}
    try:
        async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=15) as client:
            response = await client.get(f"{WIKIPEDIA}/w/api.php", params=ask)
            answer = response.raise_for_status().json()["query"]
        pages = {page["title"]: page["revisions"][0]["slots"]["main"]["content"]
                 for page in answer["pages"] if page.get("revisions")}
    except (httpx.HTTPError, ValueError, LookupError, TypeError) as e:
        logger.warning(f"No tips from Wikipedia: {e!r}")
        return None
    titles = {name: name for name in names}
    for kind in ("normalized", "redirects"):
        other = {each["from"]: each["to"] for each in answer.get(kind, [])}
        titles = {name: other.get(title, title) for name, title in titles.items()}
    return {name: (title, pages[title]) for name, title in titles.items() if title in pages}


def sentences_in(article: str) -> List[str]:
    """Without the notes, the boxes and the links"""
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", article, flags=re.DOTALL)
    for _ in range(5):  # A box can have others inside
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"'{2,}|<[^>]*>", "", text)
    return [" ".join(sentence.split()) for line in text.split("\n")
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZÅÄÖ0-9])", line)]


def find_tip(team: dict, season: int, added: List[dict], articles: Dict[str, tuple[str, str]]) -> dict:
    """The first sentence about a new team that says it had the name of the one that is missing"""
    ids = content.current.seasons[season - 1]["ids"]
    names = {team["team_name"], *(name for name, team_id in ids.items() if team_id == team["team_id"])}
    old_name = re.compile(CALLED + f"(?:{'|'.join(map(re.escape, names))})" + r"(?!\w)")
    for other in added:
        title, article = articles.get(other["team_name"], ("", ""))
        for sentence in sentences_in(article):
            if found := old_name.search(sentence):
                return {"team": other["team_id"], "text": shortened(sentence, found.start(), found.end()),
                        "url": f"{WIKIPEDIA}/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"}
    return {}


def shortened(sentence: str, start: int, end: int) -> str:
    """A long sentence is cut around what we have found"""
    first = 0 if end < QUOTE - 40 else sentence.rfind(" ", 0, start) + 1
    text = sentence[first:]
    if len(text) > QUOTE:
        text = f"{text[:text.rfind(' ', 0, QUOTE)].rstrip(' ,;:(')} …"
    return f"… {text}" if first else text


# --- What somebody has said about a club ---

NOTHING = object()  # Not the same as None, which is a known link that somebody has removed


def name_now(team_id: str) -> str:
    """On the site. The team may not have been in a table with this name yet."""
    team_id = content.id_now(team_id)
    known, latest = content.current.facts.get(team_id, {}), content.latest_entry(team_id)
    return known.get("name") or content.current.register.names_of(team_id)[-1].name or (latest[1]["team_name"] if latest else team_id)


def on_the_back(team_id: str) -> str:
    """Of the shirt with the name of today"""
    team_id = content.id_now(team_id)
    known, latest = content.current.facts.get(team_id, {}), content.current.register.names_of(team_id)[-1]
    return known.get("short_name") or latest.short_name or short_name(name_now(team_id))


def id_to_save(team_id: str) -> str:
    """The one from the name in the results. It means the same club also if somebody takes away a name that is newer."""
    season, team = content.latest_entry(team_id)
    name = next(name for name, each in content.current.seasons[season]["ids"].items() if each == team["team_id"])
    return make_slug(name) if content.id_now(make_slug(name)) == team["team_id"] else team["team_id"]


def renamed(team_id: str, new_id: str, name: str, short: str, season: int) -> dict:
    """The link that says that a team is called something else from this season on"""
    return new_name(team_id, name_now(team_id), on_the_back(team_id), new_id, name, short, season)


def problem_with(key: str, link: dict) -> str:
    """What we know that says something else, if there is something"""
    if link["kind"] == "gone":
        return ""
    register, old = content.current.register, content.id_now(link["old"])
    tables = {season: {team["team_id"] for team in get_entries("teams", season)} for season in content.current.seasons}
    new, before = content.id_now(link["new"]), register.merged.get(old)
    if before and link_key(before["old"], before["season"]) != key and (
            link["kind"] == "merged" or link["season"] > before["season"]):
        return f"{name_now(old)} har redan gått ihop med {name_now(before['new'])}, inför {before['season']}. Ta bort det först."
    if link["kind"] == "merged":
        if left := [season for season, ids in tables.items() if season >= link["season"] and old in ids]:
            return f"{name_now(old)} finns i tabellen för {max(left)}, så laget spelar för sig självt."
        back = register.merged.get(new)
        return f"{name_now(new)} har redan gått in i {name_now(old)}." if back and content.id_now(back["new"]) == old else ""

    if new != old:
        if both := [season for season, ids in tables.items() if {old, new} <= ids]:
            return f"{name_now(old)} och {name_now(new)} finns båda i tabellen för {max(both)}, så de är två lag."
        if new != link["new"]:
            return f"{link['new_name']} är ett namn som {name_now(new)} har haft."
        if former := register.former(new):
            return f"{name_now(new)} hette {former[0].name} till och med {former[0].until}, så det är en annan klubb."
    if not content.current.register_with({key: link}).is_in_order(old):
        return "Åren krockar med ett annat namn som laget har haft. Välj en annan säsong."
    return ""


def saved(path: str):
    """What the settings have there, or NOTHING"""
    value = content.current.settings
    for key in path.split("."):
        value = value.get(key, NOTHING) if isinstance(value, dict) else NOTHING
    return value


async def save(db, path: str, value):
    """Something about a club, for example that it is the same as another one. NOTHING takes it away."""
    change = {"$unset": {path: ""}} if value is NOTHING else {"$set": {path: value}}
    await db["settings"].update_one({"_id": "site"}, change, upsert=True)
    await content.content_changed(db)
    await give_club_ids(db)


def no_link(key: str):
    """What to save to take a link away. The known ones are not in the settings, so there it has to say that they are gone."""
    return None if key in KNOWN else NOTHING


# --- The numbers of the clubs ---

async def give_club_ids(db):
    """A club has a number that nobody else ever gets, whatever it is called. A new team that can be an old club with
    another name gets none until somebody has said what it is."""
    for _ in range(5):  # Somebody can have changed something at the same time
        now, waiting = content.current, {found.team["team_id"] for found in guesses().values()}
        without = [team_id for team_id in sorted(now.ids - waiting) if not now.club_id(team_id)]
        if not without:
            return
        used = [*(facts.get("club_id") for facts in FACTS.values()), *now.settings.get("club_ids", {}).values()]
        first = max([int(club_id[1:]) for club_id in used if club_id], default=0) + 1
        saved = await db["settings"].update_one(
            {"_id": "site", "content_version": now.settings.get("content_version")},
            {"$set": {f"club_ids.{team_id}": f"c{number:05}" for number, team_id in enumerate(without, first)},
             "$inc": {"content_version": 1}},
        )
        await content.refresh(db)
        if saved.matched_count:
            who = (f"{content.latest_entry(without[0])[1]['team_name']} har" if len(without) == 1
                   else f"{capital(in_words(len(without)))} nya lag har")
            await log_change(db, "Automatiken", f"{who} fått ett eget klubb-id.")
            return
