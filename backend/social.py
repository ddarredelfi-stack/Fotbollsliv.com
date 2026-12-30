"""
The posts for Instagram and X: what each template is about, its text and what the picture shows. Every number is from the
table. social_pictures.py draws the pictures, and social_queue.py decides what is sent and when.
"""
import hashlib
import json
import random
import re
from dataclasses import dataclass
from typing import Callable, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response

import content
from clubs import make_slug, surname
from colors import DARK_TEXT, UNKNOWN
from config import SITE_URL
from content import (
    ENOUGH, default_season, division_name, find_climbers, find_rivals, get_entries, id_now, series_name,
)
from sharing import place, place_among
from shirts import FOR_EVER, shirt_of
from swedish import WEEKDAYS, alphabetical, capital, county_name, decimal, in_county, listed, number

CHANNELS = {"instagram": "Instagram", "story": "Story", "x": "X"}  # Each one has a picture in its own format
RULES = {"auto": "Skicka av sig själv", "ask": "Fråga mig först", "off": "Av"}
LONGEST = {"x": 280, "instagram": 2200}  # Letters in a text
SIZES = {"instagram": (1080, 1350), "story": (1080, 1920), "x": (1600, 900), "small": (540, 675)}  # "small" is for lists

CLIMBERS, SCORERS = 12, 6  # To choose from
GREY = "#dcdfe1"

router = APIRouter(dependencies=[Depends(content.fresh_content)])

ADDRESS = re.sub(r"^https?://(www\.)?", "", SITE_URL) or "fotbollsliv.com"
LINK = re.compile(r"https?://\S*[\w/]|(?<![\w.@-])[\w-]+(?:\.[\w-]+)*"
                  r"\.(?:com|net|org|info|app|io|tv|fm|eu|se|nu|no|dk|fi|be|ly|gg|co|me)\b(?:/(?:\S*[\w/])?)?")


@dataclass
class Post:
    """What there is to send. The picture is only a description, so it can be saved with a post that has been sent."""
    name: str
    text: str
    picture: dict


@dataclass
class Choice:
    value: str
    name: str
    about: object  # A team, two teams, a scorer or the teams in a county


@dataclass(frozen=True)
class Template:
    key: str  # Also its address in the panel
    name: str
    when: str
    label: str  # Of the choice
    choices: Callable[[], List[Choice]]  # The best one first
    make: Callable[..., Post]  # Gets what it is about, and the places before
    at: str  # In Swedish time
    weekday: Optional[int] = None  # For the ones that are sent every week. The others wait until something happens.
    in_turn: Optional[Callable[[], List[Choice]]] = None  # What they take turns to be about, and not always the best one
    in_season: bool = False  # Only when matches are being played
    rule: str = "auto"  # Until somebody has chosen another one

    @property
    def time(self) -> str:
        """The tables are updated early in the morning, the day after the matches"""
        clock = self.at.replace(":", ".")
        return f"Kl. {clock} dagen efter" if self.weekday is None else f"{capital(WEEKDAYS[self.weekday])} kl. {clock}"


# --- The table ---

def all_teams() -> List[dict]:
    return get_entries("teams", default_season())


def played_enough() -> List[dict]:
    return [team for team in all_teams() if team["matches_played"] > ENOUGH]


def have_played(teams: List[dict]) -> bool:
    """Not all of them have when the season has just started, and then there is nothing to say about them"""
    return all(team["matches_played"] for team in teams)


def in_text(division: str) -> str:
    """The division in the middle of a sentence"""
    return division_name(division).replace("Division", "division")


def matches(team: dict) -> str:
    return (f"{number(team['wins'], 'vinst', 'vinster')}, {number(team['draws'], 'oavgjord', 'oavgjorda')} och "
            f"{number(team['losses'], 'förlust', 'förluster')}")


# --- The pictures ---

def picture(kind: str, lines: List[str], shirts: List[dict], band: str, **more) -> dict:
    return {"kind": kind, "lines": lines, "shirts": shirts, "band": band, "year": default_season() % 100, **more}


def dressed(entry: dict) -> dict:
    """The shirt of a team or a scorer, and the wall behind it"""
    name = entry["short_name"] if "short_name" in entry else surname(entry["player_name"])
    return {"look": shirt_of(entry), "number": entry["rank"], "name": name,
            "wall": entry["wall"], "text": entry["wall_text"]}


def describe(picture: dict) -> str:
    """For those who cannot see the picture"""
    shirts = [f"{shirt['name']} {shirt['number']}" for shirt in picture["shirts"]]
    heading = ", ".join(filter(None, [" ".join(picture["lines"]), picture.get("small")]))
    return f"{heading}. {'Tröja' if len(shirts) == 1 else 'Tröjor'}: {listed(shirts)}. {picture['band']}."


# --- The templates ---

def choose_teams(teams: List[dict]) -> List[Choice]:
    return [Choice(team["team_id"], team["team_name"], team) for team in teams]


def new_leader(team: dict, before: Optional[List[int]]) -> Post:
    points, total = decimal(team["weighted_points"]), len(all_teams())
    last_year = (f" Förra året var laget nummer {team['last_rank']}." if team["last_rank"]
                 else " Laget är nytt i tabellen i år." if team["is_new"] else "")
    return Post(
        f"Ny etta: {team['team_name']}",
        f"{team['team_name']} är etta av alla {total} lag i Supermaratontabellen.\n\n"
        f"{number(team['wins'], 'vinst', 'vinster')} och {number(team['draws'], 'oavgjord', 'oavgjorda')} i "
        f"{in_text(team['division'])} har gett {points} viktade poäng.{last_year}",
        picture("ny-etta", [f"{team['short_name']} är", "ny etta"], [dressed(team)], f"{points} viktade poäng",
                under=[place_among(1, total)]),
    )


def choose_rivals() -> List[Choice]:
    """The ones that have changed places since last year"""
    return [Choice(f"{team['team_id']}.{other['team_id']}", f"{team['short_name']} mot {other['short_name']}", (team, other))
            for team, other in find_rivals(played_enough())
            if team["last_rank"] and other["last_rank"] and team["last_rank"] > other["last_rank"]]


def passed_a_rival(teams: tuple[dict, dict], before: Optional[List[int]]) -> Post:
    """"before" is where the two were when the one behind was ahead. That was last year, unless it says something else."""
    (first, second), total = teams, len(all_teams())
    series, divisions = {series_name(team) for team in teams}, {team["division"] for team in teams}
    if len(series) == 1:
        band = series_name(first)
    elif len(divisions) == 1:
        band = division_name(first["division"])
    else:
        band = f"{division_name(first['division'])} mot {in_text(second['division'])}"
    then = "Tidigare låg" if before else "För ett år sedan var det"
    rank, other_rank = before or (first["last_rank"], second["last_rank"])
    return Post(
        f"{first['short_name']} går om {second['short_name']}",
        f"{first['team_name']} har gått om {second['team_name']}.\n\n{first['short_name']} är {place(first['rank'])} av "
        f"{total} lag och {second['short_name']} är {place(second['rank'])}. {then} {second['short_name']} "
        f"{'före' if before else 'som låg före'}, {place(other_rank)} mot {place(rank)}.",
        picture("rival", [first["short_name"], "går om", second["short_name"]], [dressed(first), dressed(second)], band),
    )


def fastest_climber(team: dict, before: Optional[List[int]]) -> Post:
    steps, move = team["last_rank"] - team["rank"], f"Från {team['last_rank']} till {team['rank']}"

    def is_fastest(others: List[dict]) -> bool:
        return all(each["last_rank"] - each["rank"] < steps for each in find_climbers(others) if each is not team)

    alone = ""
    if is_fastest(all_teams()):
        alone = " Inget annat lag i tabellen har klättrat så mycket."
    elif is_fastest([each for each in all_teams() if each["division"] == team["division"]]):
        alone = f" Inget annat lag i {in_text(team['division'])} har klättrat så mycket."
    return Post(
        f"Raketen: {team['team_name']}",
        f"{team['team_name']} har klättrat {'en plats' if steps == 1 else f'{steps} platser'} på ett år, från "
        f"{team['last_rank']} till {team['rank']}.{alone}\n\n{matches(team)}. {team['goals_for']} gjorda mål.",
        picture("raketen", [f"+{steps}"], [dressed(team)], move, under=[team["team_name"], move]),
    )


def choose_the_best() -> List[Choice]:
    best = all_teams()[:5]
    return [Choice("alla", "Alla serier", best)] if have_played(best) else []


def top_five(teams: List[dict], before: Optional[List[int]]) -> Post:
    total, best = len(all_teams()), "\n".join(
        f"{team['rank']}. {team['team_name']} ({division_name(team['division'])}) {decimal(team['weighted_points'])}"
        for team in teams
    )
    return Post(
        "Topp fem", f"De fem bästa lagen av {total}:\n\n{best}",
        picture("topp-fem", [f"Topp fem {default_season()}"], [
            dressed(team) | {"points": decimal(team["weighted_points"])} for team in teams
        ], f"Av {total} lag"),
    )


def choose_scorers() -> List[Choice]:
    scorers = [player for player in get_entries("players", default_season()) if player["team_id"]]
    return [Choice(make_slug(f"{player['player_name']} {player['team_name']}"), player["player_name"], player)
            for player in scorers[:SCORERS]]


def best_scorer(player: dict, before: Optional[List[int]]) -> Post:
    team = next(team for team in all_teams() if team["team_id"] == player["team_id"])
    is_shared = sum(each["rank"] == player["rank"] for each in get_entries("players", default_season())) > 1
    position = "etta" if player["rank"] == 1 else place(player["rank"])
    if is_shared:
        position = "delad etta" if player["rank"] == 1 else f"på delad {position} plats"
    goals, weight, total = player["goals"], decimal(player["multiplier"]), decimal(player["weighted_goals"])
    return Post(
        f"Skyttekungen: {player['player_name']}",
        f"{player['player_name']} i {team['team_name']} är {position} i skytteligan.\n\n{goals} mål i "
        f"{in_text(player['division'])} gånger seriens vikt {weight} blir {total}. Så jämför vi målskyttar i olika serier.",
        picture("skyttekungen", [f"{goals} mål"], [dressed(player)], f"{goals} × {weight} = {total}",
                small=player["player_name"]),
    )


def choose_team() -> List[Choice]:
    return choose_teams(sorted(filter(lambda team: have_played([team]), all_teams()),
                               key=lambda team: alphabetical(team["team_name"])))


def choose_shirts() -> List[Choice]:
    """Not the teams whose colours nobody knows"""
    return [choice for choice in choose_team() if shirt_of(choice.about) is not UNKNOWN]


def weekly_shirt(team: dict, before: Optional[List[int]]) -> Post:
    total, steps = len(all_teams()), team["last_rank"] and team["last_rank"] - team["rank"]
    move = ""
    if steps:
        places = "en plats" if abs(steps) == 1 else f"{abs(steps)} platser"
        move = f" {'Upp' if steps > 0 else 'Ner'} {places} sedan {default_season() - 1}."
    elif steps == 0:
        move = f" Samma plats som {default_season() - 1}."
    elif team["is_new"]:
        move = " Ny i tabellen i år."
    return Post(
        f"Veckans tröja: {team['team_name']}",
        f"Veckans tröja: {team['team_name']}, {'etta' if team['rank'] == 1 else place(team['rank'])} av {total} lag.\n\n"
        f"{matches(team)} i {in_text(team['division'])}.{move}",
        picture("veckans-troja", ["Veckans", "tröja"], [dressed(team)], place_among(team["rank"], total),
                under=[team["team_name"]]),
    )


def choose_counties() -> List[Choice]:
    counties = {}
    for team in all_teams():
        if team["county"]:
            counties.setdefault(team["county"], []).append(team)
    return [Choice(make_slug(county), county_name(county), counties[county])
            for county in sorted(counties, key=alphabetical) if have_played(counties[county][:5])]


def best_in_the_county(teams: List[dict], before: Optional[List[int]]) -> Post:
    (best, *others), total = teams, len(all_teams())
    where, position = in_county(best["county"]), "etta" if best["rank"] == 1 else place(best["rank"])
    text = f"{best['team_name']} är bäst {where}, {position} av {total} lag i hela landet.\n\n" + "\n".join(
        f"{team['rank']}. {team['team_name']}" for team in teams[:5]
    ) if others else f"{best['team_name']} är ensamt {where}, {position} av {total} lag i hela landet.\n\n{matches(best)}."
    preposition, county = where.split(" ", 1)
    return Post(
        f"Bäst {where}", text,
        picture("bast-i-lanet", [f"Bäst {preposition}", county], [
            dressed(team) | {"wall": GREY, "text": DARK_TEXT} for team in teams[:5]
        ], f"{len(teams)} lag i tabellen" if others else "Länets enda lag i tabellen"),
    )


TEMPLATES = {template.key: template for template in (
    Template("ny-etta", "Ny etta", "När ett lag tar över förstaplatsen", "Lag",
             lambda: choose_teams(all_teams()[:1]), new_leader, "08:00"),
    Template("rival", "Går om en rival", "När ett lag går om ett lag i närheten", "Lag som möts",
             choose_rivals, passed_a_rival, "18:00", rule="ask"),
    Template("raketen", "Raketen", "Laget som har klättrat mest. Bara under säsongen", "Lag",
             lambda: choose_teams(find_climbers(played_enough())[:CLIMBERS]), fastest_climber, "12:00", 2, in_season=True),
    Template("topp-fem", "Topp fem", "De fem bästa lagen. Bara under säsongen", "Serie",
             choose_the_best, top_five, "18:00", 0, in_season=True),
    Template("skyttekungen", "Skyttekungen", "När skytteligan får en ny etta", "Spelare",
             choose_scorers, best_scorer, "12:00"),
    Template("veckans-troja", "Veckans tröja", "Ett lag lottas fram varje vecka", "Lag",
             choose_team, weekly_shirt, "07:00", 0, in_turn=choose_shirts),
    Template("bast-i-lanet", "Bäst i länet", "Ett nytt län varje vecka", "Län",
             choose_counties, best_in_the_county, "12:00", 3, in_turn=choose_counties),
)}


def value_now(template: Template, value: str) -> str:
    """A team in a post that was planned earlier can have changed its name since then. A county is no team, although a team
    can be called the same."""
    return ".".join(map(id_now, value.split("."))) if template.label.startswith("Lag") else value


def find(template: Template, value: str, before: Optional[List[int]] = None) -> Optional[Choice]:
    """What the value is about, or None if it is not true any more. Without a value it is the best one. "before" is the
    places before, and it is only there when the post is about something that has happened."""
    value = value_now(template, value)
    if template.key == "rival" and before:
        teams = {team["team_id"]: team for team in all_teams()}
        first, second = (teams.get(team_id) for team_id in value.split("."))
        return Choice(value, "", (first, second)) if first and second and first["rank"] < second["rank"] else None
    choices = template.choices()
    if template.key == "skyttekungen" and before is not None:  # Somebody took over the first place
        choices = [choice for choice in choices if choice.about["rank"] == 1]
    return next((choice for choice in choices if value in ("", choice.value)), None)


def make(template: Template, value: str, before: Optional[List[int]] = None) -> Optional[Post]:
    choice = find(template, value, before)
    if choice is None:
        return None
    post = template.make(choice.about, before)
    text = f"{post.text}\n\nVilket nummer har ditt lag?\n{ADDRESS}"
    return Post(post.name, text if length_on_x(text) <= LONGEST["x"] else f"{post.text}\n\n{ADDRESS}", post.picture)


def pick(template: Template, used: List[str], week: str) -> Optional[str]:
    """Whose turn it is. "used" is what there has been already, with the latest one last."""
    values = [choice.value for choice in template.in_turn()]
    last = {value_now(template, value): i for i, value in enumerate(used)}
    if not values:
        return None
    first = min(last.get(value, -1) for value in values)  # The same week gives the same answer every time
    return random.Random(week).choice([value for value in values if last.get(value, -1) == first])


def length_on_x(text: str) -> int:
    """X counts every address as 23 letters, and most signs that are not letters as two"""
    text = LINK.sub("x" * 23, text)
    return sum(1 if ord(letter) < 0x1100 or 0x2000 <= ord(letter) <= 0x2037 else 2 for letter in text)


def length_on_instagram(text: str) -> int:
    """Buffer counts as JavaScript does, where most emojis are two, and a new line is two as well"""
    return len(text.encode("utf-16-le")) // 2 + text.count("\n")


# --- The addresses of the pictures ---

def version_of(what: object) -> str:
    """Another one when the picture, or the text, is not the same"""
    return hashlib.sha256(json.dumps([content.DRAWING, what], sort_keys=True).encode()).hexdigest()[:8]


def address(template: Template, value: str, picture: dict, size: str) -> str:
    return f"/api/social/{size}/{template.key}/{value}.jpg?v={version_of(picture)}"


def draw(picture: dict, size: str, headers: dict) -> Response:
    if size not in SIZES:
        raise HTTPException(404, "Bilden finns inte")
    from social_pictures import as_jpeg  # Needs numpy, see shirts.py

    return Response(as_jpeg(picture, size), media_type="image/jpeg", headers=headers)


@router.get("/api/social/{size}/{template}/{value}.jpg", include_in_schema=False)
def get_picture(size: str, template: str, value: str, v: str = ""):
    post = template in TEMPLATES and make(TEMPLATES[template], value)
    if not post:
        raise HTTPException(404, "Bilden finns inte")
    is_current = v == version_of(post.picture)
    return draw(post.picture, size, {"Cache-Control": FOR_EVER if is_current else "public, max-age=300, s-maxage=300"})
