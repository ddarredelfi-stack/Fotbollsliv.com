"""The parts of the admin panel for the numbers: the tables, the teams and their shirts, and where the results come from"""
import re
from collections import defaultdict
from datetime import date
from typing import Dict, List

from fastapi import APIRouter, Depends, Form, Request

import automation
import buffer
import content
import import_season
import recognize
import social_queue
from admin import (Panel, PanelError, get_owner, get_panel, latest_teams, only_from_the_panel, teams_without_colors,
                   teams_without_county)
from admin_clubs import (about_club, describe, every_team, find_team, find_teams, for_the_search, in_results, is_here,
                         is_name, one_line, short_name_now)
from automation import JOBS, get_state
from clubs import FACTS, make_slug
from colors import INK, UNKNOWN, WHITE, contrast
from config import STOCKHOLM
from content import make_team_id, plain, series_name
from database import now_utc
from recognize import name_now
from swedish import alphabetical, in_words, in_year, listed, when

router = APIRouter(prefix="/admin", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])

COUNTIES = [
    "Blekinge", "Dalarna", "Gotland", "Gävleborg", "Halland", "Jämtland", "Jönköping", "Kalmar", "Kronoberg",
    "Norrbotten", "Skåne", "Stockholm", "Södermanland", "Uppsala", "Värmland", "Västerbotten", "Västernorrland",
    "Västmanland", "Västra Götaland", "Örebro", "Östergötland",
]
PATTERNS = {
    "": "Enfärgad", "stripes": "Ränder", "hoops": "Ringar", "halves": "Halvor", "band": "Bröstband", "sash": "Snedband",
}
PARTS = {"body": "Tröjan", "second": "Andra färgen", "sleeves": "Ärmar", "collar": "Krage", "cuffs": "Ärmslut",
         "text": "Siffror"}
SHOWN = 30  # Teams in a list before somebody asks for all of them


# --- Tables ---

def find_season(season: int) -> dict:
    if season not in content.current.results:
        raise PanelError(404, "Säsongen finns inte", f"Det finns inga tabeller för {season}.")
    return content.current.results[season]


def describe_season(season: int, first: int) -> dict:
    results, teams = content.current.results[season], content.get_entries("teams", season)
    changed = results.get("updated_at") and f"Ändrad {when(results['updated_at'])} av {results['updated_by']}."
    if season > first:
        return {"season": season, "title": "Inte börjat",
                "text": f"{len(teams)} lag. Visas på sajten när den första matchen är spelad."}
    leagues = in_words(len(content.divisions_of(teams)))
    return {"season": season, "title": f"{len(teams)} lag i {leagues} {'serie' if leagues == 'en' else 'serier'}",
            "text": " ".join(filter(None, ["Visas först på sajten." if season == first else "", changed]))}


@router.get("/tabeller")
async def seasons(panel: Panel = Depends(get_panel)):
    first = content.default_season()
    return await panel.page(
        "seasons.html", "Tabeller", next_season=first + 1 if first + 1 not in content.current.results else None,
        seasons=[describe_season(season, first) for season in sorted(content.current.results, reverse=True)],
        state=await get_state(panel.db, JOBS["tabeller"]),
        has_source=automation.has_source(now_utc().astimezone(STOCKHOLM).year),
    )


@router.get("/tabeller/{season}")
async def season_page(season: int, panel: Panel = Depends(get_panel)):
    results, teams = find_season(season), content.get_entries("teams", season)
    old = panel.db["season_versions"].find({"season": season}, {"results": 0}).sort("replaced_at", -1)
    return await panel.page(
        "season.html", "Tabeller", f"Säsongen {season}", back=("Tabeller", "/admin/tabeller"), season=season,
        teams=[{**team, "series": series_name(team), "words": plain(team["team_name"])} for team in teams],
        series=series_in(teams), current=results, versions=await old.to_list(),
    )


@router.post("/tabeller/{season}/tillbaka/{version_id}")
async def undo(season: int, version_id: str, panel: Panel = Depends(get_panel)):
    if not await automation.undo(panel.db, version_id, panel.user["name"]):
        return panel.go(f"/admin/tabeller/{season}", "Versionen finns inte längre.")
    return panel.go(f"/admin/tabeller/{season}", "Den äldre versionen visas nu. Den förra finns kvar i listan.")


def series_in(teams: List[dict]) -> List[str]:
    """From the top division down"""
    divisions = content.divisions_of(teams)
    order = {series_name(team): (divisions.index(team["division"]), team["league_group"]) for team in teams}
    return sorted(order, key=order.get)


# --- Teams and shirts ---

@router.get("/lag")
async def teams_page(q: str = "", visa: str = "", hela: bool = False, panel: Panel = Depends(get_panel)):
    latest, everybody = max(content.current.seasons), every_team()
    found = find_teams(q) if q.strip() else []
    if len(found) == 1:
        return panel.go(f"/admin/lag/{found[0]['team_id']}")
    year, here = in_year(latest), [team for team in everybody if is_here(team)]
    lists = {
        "farger": ("Saknar färger", teams_without_colors(), "Alla lag har färger."),
        "lan": ("Saknar län", teams_without_county(), "Alla lag har ett län."),
        "alla": ("Spelar i år" if year == "i år" else f"Spelade {year}", here, ""),
        "borta": (f"Borta {year}", [team for team in everybody if team["season"] == latest - 1], "Inget lag är borta."),
        "bytt": ("Har bytt namn", [team for team in everybody if content.current.register.former(team["team_id"])],
                 "Inget lag har bytt namn."),
        "nya": (f"Nya {year}", [team for team in here if team["is_new"]], "Inga lag är nya."),
    }
    chosen = visa if visa in lists else next(key for key, (_, teams, _) in lists.items() if teams)
    shown = found if q.strip() else lists[chosen][1]
    return await panel.page(
        "teams.html", "Lag och tröjor", q=q, chosen="" if q.strip() else chosen, total=len(shown),
        lists=[(key, f"{name} {len(teams)}") for key, (name, teams, _) in lists.items()
               if teams or key == chosen or key not in ("farger", "lan")],
        empty="Inget lag heter eller har hetat så." if q.strip() else lists[chosen][2],
        teams=[{**team, "about": describe({"season": latest, **team})} for team in (shown if hela else shown[:SHOWN])],
        everybody=for_the_search(everybody),
    )


def color_of(shirt: dict, part: str) -> str:
    """What the form shows, also for a part that this shirt does not have"""
    instead = {"second": WHITE if contrast(shirt["body"], WHITE) > 2 else INK, "cuffs": shirt.get("sleeves", shirt["body"])}
    return shirt.get(part) or instead[part]


@router.get("/lag/{team_id}")
async def team_page(team_id: str, panel: Panel = Depends(get_panel)):
    season, team = find_team(team_id)
    if team["team_id"] != team_id:  # From before the club changed its name
        return panel.go(f"/admin/lag/{team['team_id']}")
    known, club = content.current.facts.get(team_id, {}), about_club(team)
    shirt, is_known = known.get("shirt", UNKNOWN), "shirt" in known
    where = [f"{series_name(team)}." if season == max(content.current.seasons) else f"{series_name(team)} {season}."]
    if team["matches_played"]:
        where.append(f"Nummer {team['rank']} av {len(content.get_entries('teams', season))}.")
    if not is_known:
        where.append("Laget har ingen färg än.")
    without = [other for other in teams_without_colors() if other["team_id"] != team_id]
    return await panel.page(
        "team.html", "Lag och tröjor", club["name"], back=("Lag och tröjor", "/admin/lag"), team=team, club=club,
        lead=" ".join(where), shirt=shirt, is_known=is_known, pattern=shirt.get("pattern", ""), patterns=PATTERNS,
        parts=[(part, label, color_of(shirt, part)) for part, label in PARTS.items() if part != "sleeves" or part in shirt],
        short=short_name_now(team), counties=COUNTIES, following=without[0]["team_id"] if without and not is_known else "",
    )


@router.post("/lag/{team_id}")
async def save_team(team_id: str, name: str = Form("", max_length=60), county: str = Form(""),
                    short_name: str = Form("", max_length=20), town: str = Form("", max_length=40),
                    pattern: str = Form(""), panel: Panel = Depends(get_panel)):
    season, team = find_team(team_id)
    team_id = team["team_id"]
    here, name, source = f"/admin/lag/{team_id}", one_line(name), in_results(season, team_id)
    if not is_name(name):
        return panel.go(here, "Fyll i lagets namn.")
    if county not in COUNTIES:
        return panel.go(here, "Välj ett län.")
    if any(plain(other["team_name"]) == plain(name) and other["team_id"] != team_id
           for year in content.current.seasons for other in content.get_entries("teams", year)):
        return panel.go(here, f"Det finns redan ett lag som heter {name}. Har laget bytt namn använder du knappen för det.")
    form = await panel.request.form()
    colors = {part: str(form[part]) for part in PARTS if part in form}
    if pattern not in PATTERNS or not all(re.fullmatch("#[0-9a-f]{6}", color) for color in colors.values()):
        return panel.go(here, "Välj färger till tröjan.")

    known, old_name, short = content.current.facts.get(team_id, {}), name_now(team_id), short_name_now(team)
    had_colors, shirt = "shirt" in known, new_shirt(known.get("shirt", UNKNOWN), pattern, colors)
    words = {}  # What is the same as in the results, or worked out from the name, is not something that we know
    if name != old_name:
        words["name"] = "" if name == (content.current.register.names_of(team_id)[-1].name or source["team_name"]) else name
    if county != team["county"]:
        words["county"] = "" if county == source["county"] else county
    words |= {key: one_line(text) for key, text in (("short_name", short_name), ("town", town)) if key in form}
    if words.get("short_name") == short and "short_name" not in known:
        del words["short_name"]
    facts = known | words | ({"shirt": shirt} if shirt != UNKNOWN else {})
    await save_facts(panel, team_id, facts)
    changed = [text for text, is_changed in (
        (f"heter {name}", name != old_name), ("har fått en ny tröja", shirt != known.get("shirt", UNKNOWN)),
        (f"hör till {county}", county != team["county"]),
        ("har fått nya uppgifter", any(words.get(key, "") != (known.get(key) or "") for key in ("short_name", "town")
                                       if key in words)),
    ) if is_changed]
    if changed:
        await panel.log(f"{old_name} {listed(changed)}")
    following = teams_without_colors()
    if not had_colors and shirt != UNKNOWN and following:
        return panel.go(f"/admin/lag/{following[0]['team_id']}", f"{name} är sparat. Här är nästa lag utan färger.")
    return panel.go(here, f"{name} är sparat." if changed else "Inget var ändrat.")


def new_shirt(old: dict, pattern: str, colors: dict) -> dict:
    """What was not changed in the form stays as it was. A field that was not sent is not changed either."""
    shirt = old | {part: color for part, color in colors.items() if color != color_of(old, part)}
    if pattern != old.get("pattern", ""):
        shirt = {part: color for part, color in shirt.items() if part not in ("pattern", "stripe")}
        shirt |= {"pattern": pattern} if pattern else {}
    if not shirt.get("pattern"):
        shirt.pop("second", None)
    elif "second" not in shirt:
        shirt["second"] = colors.get("second") or color_of(shirt, "second")
    return shirt


async def save_facts(panel: Panel, team_id: str, facts: dict):
    """Only what we do not know already, so that a correction in the file still counts"""
    before = content.current.known_before(team_id) | FACTS.get(team_id, {})
    changes = {key: value for key, value in facts.items() if value != before.get(key, "")}
    if changes != content.current.settings.get("facts", {}).get(team_id, {}):
        await panel.db["settings"].update_one({"_id": "site"}, {"$set": {f"facts.{team_id}": changes}}, upsert=True)
        await content.content_changed(panel.db)


# --- Where the results come from ---

@router.get("/kallor")
async def sources_page(serie: str = "", panel: Panel = Depends(get_panel)):
    season = max(content.current.seasons)
    teams, tables = content.get_entries("teams", season), await get_state(panel.db, JOBS["tabeller"])
    today = now_utc().astimezone(STOCKHOLM).date()
    has_source = automation.has_source(today.year)
    series, checked = series_in(teams), has_source and tables["last_run"] and tables["last_run"]["started_at"]
    posts = await get_state(panel.db, JOBS["inlagg"])
    places, problem = social_queue.list_accounts(posts), social_queue.problem_with_buffer(posts)
    return await panel.page(
        "sources.html", "Källor", season=season, checked=checked, is_on=has_source and tables["on"], series=series,
        last_season=import_season.LAST_SEASON,
        places=places, problem=problem, has_key=bool(buffer.BUFFER_API_KEY), unknown=len(recognize.guesses()),
        has_steps=problem == social_queue.WRONG_KEY or not any(place["choices"] for place in places),
        chosen=next((name for name in series if make_slug(name) == serie), series[0]),
        teams={name: sorted((team for team in teams if series_name(team) == name),
                            key=lambda team: alphabetical(team["team_name"])) for name in series},
        first_day=f"{season}-01-01", last_day=min(today, date(season, 12, 31)).isoformat(), total=len(teams),
    )


def recognised_by_numbers() -> Dict[str, List[str]]:
    """The id of a team in the latest table -> what the source calls it. We call it something else."""
    names, here = defaultdict(list), {team["team_id"] for team in latest_teams()}
    for each in content.current.settings.get("spellings", []):
        if each.get("by_numbers") and make_team_id(each["name"]) in here:
            names[make_team_id(each["name"])].append(each["spelling"])
    return names


@router.get("/kallor/lag")
async def recognised_teams(hela: bool = False, panel: Panel = Depends(get_panel)):
    """How the automation has found out which club each team in the latest table is"""
    everybody, others, unknown = latest_teams(), recognised_by_numbers(), len(recognize.guesses())
    teams = [{**team, "in_source": listed(others[team["team_id"]])} for team in everybody if team["team_id"] in others]
    return await panel.page(
        "recognised.html", "Källor", "Igenkända lag", back=("Källor", "/admin/kallor"), unknown=unknown,
        season=max(content.current.seasons), same_name=len(everybody) - len(teams) - unknown, total=len(teams),
        teams=teams if hela else teams[:SHOWN],
    )


@router.post("/kallor/konton")
async def choose_accounts(request: Request, panel: Panel = Depends(get_owner)):
    """Where the posts are sent"""
    names = await social_queue.choose_accounts(panel.db, {key: str(value) for key, value in (await request.form()).items()})
    text = f"Inläggen skickas till {listed(names)}" if names else "Inget konto är valt, så inget skickas"
    await panel.log(text)
    return panel.go("/admin/kallor#konton", f"{text}.")


@router.post("/kallor/konton/kontrollera")
async def check_accounts(panel: Panel = Depends(get_panel)):
    """Somebody has just put something right at Buffer"""
    return panel.go("/admin/kallor#konton", await social_queue.check_accounts(panel.db) or "Kontona är kontrollerade.")


@router.post("/kallor/resultat")
async def save_result(home: str = Form(""), away: str = Form(""), home_goals: str = Form(""), away_goals: str = Form(""),
                      day: str = Form(""), panel: Panel = Depends(get_panel)):
    season, today = max(content.current.seasons), now_utc().astimezone(STOCKHOLM).date()
    teams = {team["team_id"]: team for team in content.get_entries("teams", season)}
    one, other = teams.get(home), teams.get(away)
    here = "/admin/kallor" + (f"?serie={make_slug(series_name(one))}" if one else "")
    if not one or not other or one == other:
        return panel.go(here, "Välj två olika lag.")
    if series_name(one) != series_name(other):
        return panel.go(here, f"{one['team_name']} och {other['team_name']} spelar inte i samma serie.")
    if not all(re.fullmatch(r"\d\d?", goals) and int(goals) <= 30 for goals in (home_goals, away_goals)):
        return panel.go(here, "Fyll i hur många mål lagen gjorde, från 0 till 30.")
    try:
        played_on = date.fromisoformat(day)
    except ValueError:
        return panel.go(here, "Välj vilken dag matchen spelades.")
    if played_on > today or played_on.year != season:
        return panel.go(here, f"Matchen måste vara spelad {season}, och senast i dag.")
    await automation.add_result(panel.db, played_on, home, away, int(home_goals), int(away_goals), panel.user["name"])
    return panel.go(here, f"{one['short_name']} mot {other['short_name']}, {int(home_goals)}–{int(away_goals)}, är sparat. "
                          f"Blev det fel går du tillbaka under Tabeller, {season}.")
