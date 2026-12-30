"""
What somebody has to decide before the site goes on: posts for Instagram and X, new tables that look strange, and what we
do not know about a team. Each question is a line in the list of what to do, and it is gone when it is answered. What
somebody has said about a team can be undone.
"""
import secrets
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Awaitable, Callable, List, Optional, Union
from urllib.parse import quote

import automation
import content
import import_season
import recognize
import social_queue
from automation import FEW, by_name, played
from clubs import make_slug
from content import in_text
from database import log_change, now_utc
from recognize import NOTHING, Candidate
from register import link_key
from social import version_of
from social_queue import Item, names_of, when_sent
from swedish import capital, in_words, in_year, number, placed

SHOWN = 6  # Teams in a question


@dataclass
class Question:
    key: str
    title: str
    todo: str  # In the list of what to do
    text: str  # On the start page
    why: Union[str, List[str]]
    # Gets the database, the answer and who it is from. None if a yes or a no is not enough: then there is a page for it.
    answer: Optional[Callable[[object, bool, str], Awaitable[Optional[str]]]]
    yes: str = "Ja, det stämmer"
    no: str = "Nej, behåll den förra"
    no_url: str = ""  # Where it can be put right, if a no is not enough
    hint: str = ""
    teams: List[dict] = field(default_factory=list)  # Each with a note
    rest: Optional[tuple[str, str]] = None  # The other teams, and a note about them
    pair: List[dict] = field(default_factory=list)  # Or two teams next to each other, or one that has nobody next to it
    years: tuple[int, ...] = ()  # Under the two shirts
    item: Optional[Item] = None  # Or a post for Instagram and X. Then its text is shown, and not the reason.
    change_url: str = ""
    links: List[tuple[str, str]] = field(default_factory=list)
    page: str = ""  # Where it is answered, if it is not here
    team_ids: List[str] = field(default_factory=list)  # The ones that it is about, so that their own pages have it too

    @property
    def shirt(self) -> Optional[str]:
        """The picture on the start page"""
        teams = self.pair[1:] or self.pair or self.teams
        return teams[0]["shirt"] if teams else None

    @property
    def url(self) -> str:
        return self.page or f"/admin/godkann#{quote(self.key)}"


async def remember(db, title: str, yes: bool, by: str, log: str = "", **more):
    """For the list of answers. What it leads to is saved in the settings, since these are removed after a year. "more" is
    what the list says instead of a yes or a no, and how to undo it."""
    now = now_utc()
    await db["approvals"].insert_one({"_id": secrets.token_hex(8), "title": title, "status": "yes" if yes else "no",
                                      "created_at": now, "decided_at": now, "decided_by": by, **more})
    await log_change(db, by, log or f"{title} {'Ja' if yes else 'Nej'}")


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
    key, series = f"{season} {name}", in_text(name)
    most = max(map(played, teams))
    behind = sorted((team for team in teams if most - played(team) > FEW),
                    key=lambda team: (played(team), content.by_rank(team)))
    ahead = [played(team) for team in teams if most - played(team) <= FEW]

    def matches(teams_played: List[int]) -> str:
        fewest, highest = min(teams_played), max(teams_played)
        return f"{fewest}" if fewest == highest else f"{fewest} till {highest}"

    numbers = f"{capital(in_words(len(behind), 'ett'))} lag har spelat {matches(list(map(played, behind)))}"
    others = f"{in_words(len(ahead), 'ett')} har spelat {matches(ahead)}"
    title = f"Stämmer tabellen i {series}?"

    async def answer(db, yes: bool, by: str) -> str:
        await db["settings"].update_one({"_id": "site"}, {"$addToSet": {"checked_tables": key}}, upsert=True)
        await remember(db, title, yes, by)
        return "Klart. Du får inte frågan igen i år."

    return Question(
        key, title, f"Tabellen i {series} ser ojämn ut", f"{numbers} matcher, och {others}.",
        f"lagen har inte spelat lika många matcher. {numbers}, och {others}.", answer,
        no="Nej, jag rättar den",
        no_url=f"/admin/tabeller/{season}" if content.current.is_locked(season) else f"/admin/kallor?serie={make_slug(name)}",
        hint="Jämför gärna med källan innan du svarar.",
        teams=[describe(team["team_name"], number(played(team), "match", "matcher"), True) for team in behind[:SHOWN]],
        rest=(f"De andra {in_words(len(teams) - min(len(behind), SHOWN))} lagen", f"{matches(ahead)} matcher")
        if len(behind) <= SHOWN else (f"Och {in_words(len(teams) - SHOWN)} till", ""),
        links=[("Öppna källan", import_season.page_url(division, season))] if division in import_season.PAGES else [],
    )


# --- Teams that are not in the new tables ---

def tables_of(season: int) -> str:
    return "årets tabeller" if in_year(season) == "i år" else f"tabellerna för {season}"


def find_missing_teams() -> List[Question]:
    season, guesses = recognize.compared_season(), recognize.guesses()
    found = [(team, guesses.get(team["team_id"])) for team in recognize.missing_teams()]
    return [*(about_new_name(team, new, season) for team, new in found if new),
            *(about_missing_team(team, season) for team, new in found if not new)]


def about_new_name(team: dict, found: Candidate, season: int) -> Question:
    old, new, tip = team["team_name"], found.team["team_name"], found.tip
    title, is_new = f"Heter {old} numera {new}?", f"är nytt {in_year(season)}"
    if found.is_from_same_town:
        why, short = f"{is_new} och kommer också från {team['town']}", f"{is_new} och kommer från samma ort"
    elif found.has_town_in_name:
        why = short = f"{is_new} och har {team['town']} i namnet"
    elif tip:
        why = short = is_new
    else:
        why = short = f"{is_new}, och namnen liknar varandra"

    async def answer(db, yes: bool, by: str) -> Optional[str]:
        if yes:  # After a no there is more to say, and a page for it
            link = recognize.renamed(team["team_id"], found.team["team_id"], new, "", season)
            return await say_what_happened(db, team, link, by, title)

    return Question(
        f"namn {team['team_id']}", title, title,
        f"{'Samma ort, och ' if found.is_from_same_town else ''}Wikipedia nämner båda namnen." if tip else f"Laget {short}.",
        [f"{old} finns inte i {tables_of(season)}.", f"{new} {why}.", *([f"Wikipedia skriver: ”{tip['text']}”"] if tip else [])],
        answer, yes="Ja, samma lag", no="Nej, något annat", no_url=page_about(team),
        hint=f"Svarar du ja följer historiken, följarna och de gamla länkarna med. Tills dess visas {new} som ett nytt lag.",
        pair=[team, found.team], years=(season - 1, season), links=[("Läs på Wikipedia", tip["url"])] if tip else [],
        team_ids=[team["team_id"], found.team["team_id"]],
    )


def page_about(team: dict) -> str:
    """Where somebody can say more than a yes or a no"""
    return f"/admin/godkann/lag/{team['team_id']}"


def about_missing_team(team: dict, season: int) -> Question:
    title, (place, count) = question_about(team), recognize.place_in_series(team, season - 1)
    divisions = content.divisions_of(content.get_entries("teams", season - 1))
    below = divisions[divisions.index(team["division"]) + 1:]
    came = f"laget kom {placed(place, count)} i {in_text(content.series_name(team))} {season - 1}"
    not_there = f"i {tables_of(season)}{'' if recognize.tip_about(team, season) is None else ', och Wikipedia ger inget svar'}"
    if place <= count / 2:
        why = f"{came} och åkte alltså inte ur. Ändå finns det inte {not_there}."
    elif below:
        why = (f"{came}. Åkte det ur borde det finnas i {in_text(content.division_name(below[0]))}, men det finns inte alls "
               f"{not_there}.")
    else:
        why = f"{came}. Åkte det inte ur i kvalet borde det finnas kvar, men det finns inte {not_there}."
    return Question(
        f"borta {team['team_id']}", title, title,
        f"Laget kom {placed(place, count)} i sin serie {season - 1}, men finns inte i {tables_of(season)}.", why, None,
        hint="Lagets sida ligger kvar på sajten tills du har svarat.", pair=[team], years=(season - 1, season),
        page=page_about(team), team_ids=[team["team_id"]],
    )


def question_about(team: dict) -> str:
    return f"Vart tog {team['team_name']} vägen?"


async def say_what_happened(db, team: dict, link: dict, by: str, question: str = "") -> str:
    """Save the answer about a team that is not in the new tables, and give back what to say to the one who answered.
    "question" is the one that had the new name in it, if the answer was a yes."""
    name, season = team["team_name"], link["season"]
    if link["kind"] == "name":
        done, label, text = f"{name} heter {link['new_name']} från {season}", "Bytt namn", f"Heter {link['new_name']}."
    elif link["kind"] == "merged":
        other = recognize.name_now(link["new"])
        done, label, text = f"{name} har gått ihop med {other}", "Gått ihop", f"Gick ihop med {other}."
    else:
        done, label, text = f"{name} spelar inte i de här serierna {season}", "Spelar inte", ""
    await save_about_team(db, team, f"links.{link_key(link['old'], season)}", link, question or question_about(team), True,
                          by, done, **{} if question else {"label": label, "text": text})
    if link["kind"] == "gone":
        return f"Klart. Sidan för {name} ligger kvar."
    return f"Klart. {done}.{' Följarna är flyttade.' if link.get('followers') else ''}"


async def save_about_team(db, team: dict, path: str, value, title: str, yes: bool, by: str, log: str, **more):
    """Each answer about a team is one thing in the settings. What was there before is remembered, so it can be undone."""
    before = recognize.saved(path)
    undo = {"path": path, "after": value, "team_id": team["team_id"], "team_name": team["team_name"]}
    await recognize.save(db, path, value)
    await remember(db, title, yes, by, log, undo=undo | ({} if before is NOTHING else {"before": before}), **more)


def can_undo(answer: dict) -> bool:
    """Not if it has been changed on the page of the team since then"""
    return "undo" in answer and recognize.saved(answer["undo"]["path"]) == answer["undo"]["after"]


async def undo_answer(db, approval_id: str, by: str) -> Optional[str]:
    """None if it is too late"""
    waiting = {"_id": approval_id, "is_undone": {"$exists": False}}
    answer = await db["approvals"].find_one(waiting)
    if not answer or not can_undo(answer):
        return None
    if not (await db["approvals"].update_one(waiting, {"$set": {"is_undone": True}})).modified_count:
        return None
    undo = answer["undo"]
    await recognize.save(db, undo["path"], undo.get("before", NOTHING))
    await log_change(db, by, f"Svaret på frågan ”{answer['title']}” är ångrat")
    is_waiting = any(undo["team_id"] in question.team_ids for question in find_team_questions())
    return f"Ångrat. Frågan om {undo['team_name']} väntar igen." if is_waiting else "Ångrat."


# --- Second teams ---

def find_second_teams() -> List[Question]:
    """The two are no rivals, whatever the table says"""
    return [about_second_team(team, club) for team, club in recognize.second_teams(content.default_season())
            if "second_team_of" not in content.current.facts.get(team["team_id"], {})]


def about_second_team(team: dict, club: dict) -> Question:
    name, title = team["team_name"], f"Är {team['team_name']} andralaget till {club['team_name']}?"

    async def answer(db, yes: bool, by: str) -> str:
        what = f"andralag till {club['team_name']}" if yes else "en egen klubb"
        await save_about_team(db, team, f"facts.{team['team_id']}.second_team_of",
                              recognize.id_to_save(club["team_id"]) if yes else "", title, yes, by, f"{name} är {what}")
        return f"Klart. {name} räknas som {what}."

    return Question(
        f"andralag {team['team_id']}", title, f"Är {name} ett andralag?",
        f"Laget är nytt i tabellen {in_year(content.default_season())}." if team["is_new"] else "Namnen liknar varandra.",
        f"{'laget är nytt i tabellen, och ' if team['is_new'] else ''}namnet liknar ett lag vi redan har.", answer,
        yes="Ja, andralag", no="Nej, egen klubb", hint="Svaret sparas. Du får inte frågan igen nästa år.",
        pair=[club, team], team_ids=[team["team_id"]],
    )


# --- All of them ---

def find_team_questions() -> List[Question]:
    return [*find_missing_teams(), *find_second_teams()]


async def find_questions(db) -> List[Question]:
    waiting = await db["approvals"].find({"status": "waiting"}).sort("created_at", 1).to_list()
    return [*await find_social_questions(db), *map(about_tables, waiting), *find_uneven_tables(), *find_team_questions()]
