"""
What somebody has to decide before the site goes on: posts for Instagram and X, new tables that look strange, and what we
do not know about a team. Each question is a line in the list of what to do, and it is gone when it is answered.
"""
import secrets
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Awaitable, Callable, List, Optional, Union

import automation
import content
import import_season
import social_queue
from automation import FEW, by_name, played
from database import log_change, now_utc
from social import version_of
from social_queue import Item, names_of, when_sent
from swedish import capital, in_words, number

SHOWN = 6  # Teams in a question


@dataclass
class Question:
    key: str
    title: str
    todo: str  # In the list of what to do
    text: str  # On the start page
    why: Union[str, List[str]]
    answer: Callable[[object, bool, str], Awaitable[Optional[str]]]  # Gets the database, the answer and who it is from
    yes: str = "Ja, det stämmer"
    no: str = "Nej, behåll den förra"
    no_url: str = ""  # Where it can be put right, if a no is not enough
    hint: str = ""
    teams: List[dict] = field(default_factory=list)  # Each with a note
    rest: Optional[tuple[str, str]] = None  # The other teams, and a note about them
    pair: List[dict] = field(default_factory=list)  # Or two teams next to each other
    item: Optional[Item] = None  # Or a post for Instagram and X. Then its text is shown, and not the reason.
    change_url: str = ""
    links: List[tuple[str, str]] = field(default_factory=list)

    @property
    def shirt(self) -> Optional[str]:
        """The picture on the start page"""
        teams = self.pair[1:] or self.teams
        return teams[0]["shirt"] if teams else None


async def remember(db, title: str, yes: bool, by: str):
    """For the list of answers. What it leads to is saved in the settings, since these are removed after a year."""
    now = now_utc()
    await db["approvals"].insert_one({"_id": secrets.token_hex(8), "title": title, "status": "yes" if yes else "no",
                                      "created_at": now, "decided_at": now, "decided_by": by})
    await log_change(db, by, f"{title} {'Ja' if yes else 'Nej'}")


# --- Posts for Instagram and X ---

def about_post(item: Item, state: dict) -> Question:
    name, where, time = item.post.name, names_of(item.saved["channels"]), when_sent(item.saved["send_at"])
    if item.is_changed:
        reason = "Du frågas för att tabellen har ändrats sedan texten skrevs."
    elif item.is_unsure:
        reason = "En ny tabell väntar på ditt svar, så siffrorna kan vara gamla."
    elif state["ask"]:
        reason = "Du frågas före varje inlägg."
    else:
        reason = f"Mallen ”{item.template.name}” frågar alltid först."

    async def answer(db, yes: bool, by: str) -> Optional[str]:
        if not await (social_queue.approve(db, item, by) if yes else social_queue.say_no(db, item, by)):
            return None
        await remember(db, f"Ska inlägget ”{name}” skickas?", yes, by)
        return f"Inlägget skickas {time}." if yes else "Inlägget hoppas över."

    return Question(
        f"{item.key} {item.version}", "Ska inlägget skickas?", f"Inlägget ”{name}” väntar på ditt ja",
        f"{name}. {where}, {time}.", "", answer,
        yes="Ja, skicka", no="Nej, hoppa över", hint=f"Skickas till {where} {time}. {reason}", item=item,
        change_url=f"/admin/inlagg/{item.key}",
    )


def about_failed_post(item: Item, channel: str) -> Question:
    """Nobody but a person can know if it is too late to send it again"""
    name, error, at = item.post.name, item.failed[channel], item.saved["deliveries"][channel]["at"]
    where = {"instagram": "på Instagram", "story": "som story på Instagram", "x": "på X"}[channel]

    async def answer(db, yes: bool, by: str) -> Optional[str]:
        if not await social_queue.try_again(db, item, channel, yes, by):
            return None
        await remember(db, f"Ska inlägget ”{name}” skickas igen?", yes, by)
        return "Inlägget skickas igen så snart som möjligt." if yes else "Inlägget skickas inte igen."

    return Question(
        f"{item.key} {channel} {version_of(at.isoformat())}", "Ska inlägget skickas igen?",  # Not the same as the last time
        f"Inlägget ”{name}” kom inte ut {where}",
        f"{name} kom inte ut {where}.", f"inlägget kom inte ut {where}. {error}", answer,
        yes="Ja, skicka igen", no="Nej, låt bli", item=item,
    )


async def find_social_questions(db) -> List[Question]:
    state = await automation.get_state(db, automation.JOBS["inlagg"])
    items = await social_queue.find_items(db, {"status": {"$in": ["planned", "sending"]}})
    return [*(about_post(item, state) for item in items if social_queue.is_waiting(item, state)),
            *(about_failed_post(item, channel) for item in items for channel in item.failed)]


# --- New tables ---

def changed_teams(old: Optional[dict], new: dict) -> List[dict]:
    """The strange ones first"""
    before, after = by_name(old), by_name(new)
    gone = [(team, "Borta") for name, team in before.items() if name not in after]
    added = [(team, "Nytt") for name, team in after.items() if name not in before]
    fewer = [(team, f"{number(played(team), 'match', 'matcher')}, förut {played(before[name])}")
             for name, team in after.items() if name in before and played(team) < played(before[name])]
    deducted = [(team, f"{team.get('deducted', 0)} poängs avdrag") for name, team in after.items()
                if name in before and team.get("deducted", 0) != before[name].get("deducted", 0)]
    return [describe(team["team_name"], note, True) for team, note in [*gone, *added, *fewer, *deducted]]


def describe(name: str, note: str, is_odd: bool = False) -> dict:
    """A team as it is shown on the site now, if it is there"""
    found = content.latest_entry(content.make_team_id(name))
    return {"name": found[1]["team_name"] if found else name, "shirt": found and found[1]["shirt"], "note": note,
            "is_odd": is_odd}


def about_tables(approval: dict) -> Question:
    season, new = approval["season"], approval["results"]
    teams = changed_teams(content.current.results.get(season), new)

    async def answer(db, yes: bool, by: str) -> Optional[str]:
        if not await automation.decide(db, approval["_id"], yes, by):
            return None
        return (f"Klart. De nya tabellerna för {season} är publicerade." if yes
                else "Klart. De förra tabellerna ligger kvar tills källan har något nytt.")

    return Question(
        approval["_id"], f"Stämmer de nya tabellerna för {season}?", f"Tabellerna för {season} väntar på ditt ja",
        capital(approval["reasons"][0]).rstrip(".") + ".", approval["reasons"], answer,
        hint="Jämför gärna med källan innan du svarar. Tills dess visas de förra tabellerna.",
        teams=teams[:SHOWN],
        rest=(f"{capital(in_words(len(teams) - SHOWN, 'ett'))} lag till", "") if len(teams) > SHOWN else None,
        links=[("Se allt som ändras", f"/admin/godkann/{approval['_id']}"),
               *[("Öppna källan", source) for source in new["source"][:1]]],
    )


# --- Teams that have not played as many matches as the others ---

def find_uneven_tables() -> List[Question]:
    """A few matches are only postponed. If it is more than that, something may be missing in the source."""
    season, series = content.default_season(), defaultdict(list)
    for team in content.get_entries("teams", season):
        series[team["division"], content.series_name(team)].append(team)
    checked = content.current.settings.get("checked_tables", [])
    return [about_uneven_table(season, division, name, teams) for (division, name), teams in series.items()
            if f"{season} {name}" not in checked
            and max(map(played, teams)) - min(map(played, teams)) > FEW]


def about_uneven_table(season: int, division: str, name: str, teams: List[dict]) -> Question:
    key, in_text = f"{season} {name}", name.replace("Division", "division")
    most = max(map(played, teams))
    behind = sorted((team for team in teams if most - played(team) > FEW), key=lambda team: (played(team), team["rank"]))
    ahead = [played(team) for team in teams if most - played(team) <= FEW]

    def matches(teams_played: List[int]) -> str:
        fewest, highest = min(teams_played), max(teams_played)
        return f"{fewest}" if fewest == highest else f"{fewest} till {highest}"

    numbers = f"{capital(in_words(len(behind), 'ett'))} lag har spelat {matches(list(map(played, behind)))}"
    others = f"{in_words(len(ahead), 'ett')} har spelat {matches(ahead)}"
    title = f"Stämmer tabellen i {in_text}?"

    async def answer(db, yes: bool, by: str) -> str:
        await db["settings"].update_one({"_id": "site"}, {"$addToSet": {"checked_tables": key}}, upsert=True)
        await remember(db, title, yes, by)
        return "Klart. Du får inte frågan igen i år."

    return Question(
        key, title, f"Tabellen i {in_text} ser ojämn ut", f"{numbers} matcher, och {others}.",
        f"lagen har inte spelat lika många matcher. {numbers}, och {others}.", answer,
        no="Nej, jag rättar den", no_url=f"/admin/kallor?serie={content.make_team_id(name)}",
        hint="Jämför gärna med källan innan du svarar.",
        teams=[describe(team["team_name"], number(played(team), "match", "matcher"), True) for team in behind[:SHOWN]],
        rest=(f"De andra {in_words(len(teams) - min(len(behind), SHOWN))} lagen", f"{matches(ahead)} matcher")
        if len(behind) <= SHOWN else (f"Och {in_words(len(teams) - SHOWN)} till", ""),
        links=[("Öppna källan", import_season.page_url(division, season))] if division in import_season.PAGES else [],
    )


# --- Second teams ---

def find_second_teams() -> List[Question]:
    """"IF Karlstad 2" can be the second team of IF Karlstad. The two are no rivals, whatever the table says."""
    teams = content.get_entries("teams", content.default_season())
    pairs = [(team, club) for team in teams for club in teams if team["team_name"].startswith(f"{club['team_name']} ")]
    return [about_second_team(team, club) for team, club in pairs
            if "second_team_of" not in content.current.facts.get(team["team_id"], {})]


def about_second_team(team: dict, club: dict) -> Question:
    name, title = team["team_name"], f"Är {team['team_name']} andralaget till {club['team_name']}?"

    async def answer(db, yes: bool, by: str) -> str:
        await db["settings"].update_one(
            {"_id": "site"}, {"$set": {f"facts.{team['team_id']}.second_team_of": club["team_id"] if yes else ""}},
            upsert=True,
        )
        await content.content_changed(db)
        await remember(db, title, yes, by)
        return f"Klart. {name} räknas som {f'andralag till {club["team_name"]}' if yes else 'en egen klubb'}."

    return Question(
        f"andralag {team['team_id']}", title, f"Är {name} ett andralag?",
        "Laget är nytt i tabellen i år." if team["is_new"] else "Namnen liknar varandra.",
        f"{'laget är nytt i tabellen, och ' if team['is_new'] else ''}namnet liknar ett lag vi redan har.", answer,
        yes="Ja, andralag", no="Nej, egen klubb", hint="Svaret sparas. Du får inte frågan igen nästa år.",
        pair=[club, team],
    )


# --- All of them ---

async def find_questions(db) -> List[Question]:
    waiting = await db["approvals"].find({"status": "waiting"}).sort("created_at", 1).to_list()
    return [*await find_social_questions(db), *map(about_tables, waiting), *find_uneven_tables(), *find_second_teams()]
