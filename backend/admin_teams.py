"""The parts of the admin panel for the numbers: the tables, the teams and their shirts, and where the results come from"""
import difflib
import re
from datetime import date
from typing import List

from fastapi import APIRouter, Depends, Form, Request

import automation
import buffer
import content
import import_season
import social_queue
from admin import (Panel, PanelError, get_owner, get_panel, latest_teams, only_from_the_panel, teams_without_colors,
                   teams_without_county)
from automation import JOBS, get_state
from clubs import FACTS
from colors import INK, UNKNOWN, WHITE, contrast
from config import STOCKHOLM
from content import make_team_id, plain, series_name
from database import now_utc
from swedish import alphabetical, in_words, listed, when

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

def words_of(team: dict) -> str:
    """What somebody can write to find it"""
    return plain(f"{team['team_name']} {team['short_name']} {team['town'] or ''}")


def find_teams(words: str) -> List[dict]:
    """The one with exactly that name first"""
    wanted = plain(" ".join(words.split()))
    found = [team for team in latest_teams() if wanted in words_of(team)]
    return sorted(found, key=lambda team: (wanted not in map(plain, (team["team_name"], team["short_name"])),
                                           alphabetical(team["team_name"])))


@router.get("/lag")
async def teams_page(q: str = "", visa: str = "", hela: bool = False, panel: Panel = Depends(get_panel)):
    everybody = latest_teams()
    found = find_teams(q) if q.strip() else []
    if len(found) == 1:
        return panel.go(f"/admin/lag/{found[0]['team_id']}")
    lists = {
        "farger": ("Saknar färger", teams_without_colors()), "lan": ("Saknar län", teams_without_county()),
        "nya": ("Nya i år", [team for team in everybody if team["is_new"]]), "alla": ("Alla", everybody),
    }
    chosen = visa if visa in lists else next(key for key, (_, teams) in lists.items() if teams)
    shown = found if q.strip() else lists[chosen][1]
    return await panel.page(
        "teams.html", "Lag och tröjor", q=q, chosen="" if q.strip() else chosen, total=len(shown),
        lists=[(key, f"{name} {len(teams)}" if key == "alla" else f"{name}, {len(teams)}")
               for key, (name, teams) in lists.items() if teams or key in ("farger", chosen)],
        teams=[{**team, "series": series_name(team)} for team in (shown if hela else shown[:SHOWN])],
        everybody=for_the_search(everybody),
    )


def for_the_search(teams: List[dict]) -> List[list]:
    """What the browser needs to give suggestions while somebody is writing"""
    return [[team["team_id"], team["team_name"], series_name(team), team["shirt"], words_of(team)] for team in teams]


def find_team(team_id: str) -> tuple[int, dict]:
    """A team, and the latest season that it was in"""
    found = content.latest_entry(team_id)
    if not found:
        raise PanelError(404, "Laget finns inte", "Det finns inget lag på den adressen. Sök upp det i listan.")
    return found


def in_results(season: int, team_id: str) -> dict:
    """As the source has it"""
    return next(team for team in content.current.results[season]["teams"] if make_team_id(team["team_name"]) == team_id)


def color_of(shirt: dict, part: str) -> str:
    """What the form shows, also for a part that this shirt does not have"""
    instead = {"second": WHITE if contrast(shirt["body"], WHITE) > 2 else INK, "cuffs": shirt.get("sleeves", shirt["body"])}
    return shirt.get(part) or instead[part]


def could_be(name: str) -> List[dict]:
    """The teams that have never been in the same table as this one. It can be one of them with another name."""
    latest = {}
    for season in sorted(content.current.seasons):
        for team in content.get_entries("teams", season):
            latest[team["team_id"]] = (season, team)
    return sorted(
        ({"team_id": team_id, "name": team["team_name"], "season": season, "source": source}
         for team_id, (season, team) in latest.items()
         if (source := in_results(season, team_id)["team_name"]) != name
         and not automation.seasons_with_both(name, source)),
        key=lambda other: alphabetical(other["name"]),
    )


@router.get("/lag/{team_id}")
async def team_page(team_id: str, panel: Panel = Depends(get_panel)):
    season, team = find_team(team_id)
    known, name = content.current.facts.get(team_id, {}), in_results(season, team_id)["team_name"]
    shirt, is_known = known.get("shirt", UNKNOWN), "shirt" in known
    others = could_be(name)
    names = {plain(other["name"]): other for other in others}
    is_new = season == max(content.current.seasons) and not any(
        other["team_id"] == team_id for year in content.current.seasons if year < season
        for other in content.get_entries("teams", year))
    where = [f"{series_name(team)}." if season == max(content.current.seasons) else f"{series_name(team)} {season}."]
    if team["matches_played"]:
        where.append(f"Nummer {team['rank']} av {len(content.get_entries('teams', season))}.")
    if not is_known:
        where.append("Laget har ingen färg än.")
    without = [other for other in teams_without_colors() if other["team_id"] != team_id]
    return await panel.page(
        "team.html", "Lag och tröjor", team["team_name"], back=("Lag och tröjor", "/admin/lag"), team=team,
        lead=" ".join(where), shirt=shirt, is_known=is_known, pattern=shirt.get("pattern", ""), patterns=PATTERNS,
        parts=[(part, label, color_of(shirt, part)) for part, label in PARTS.items() if part != "sleeves" or part in shirt],
        short=known.get("short_name") or team["short_name"], counties=COUNTIES, name=name, others=others,
        spellings=[each["spelling"] for each in content.current.settings.get("spellings", []) if each["name"] == name],
        similar=[names[found] for found in difflib.get_close_matches(plain(team["team_name"]), names, 2, 0.65)] if is_new else [],
        following=without[0]["team_id"] if without and not is_known else "",
    )


@router.post("/lag/{team_id}")
async def save_team(team_id: str, name: str = Form("", max_length=60), county: str = Form(""),
                    short_name: str = Form("", max_length=20), town: str = Form("", max_length=40),
                    pattern: str = Form(""), same_as: str = Form(""), panel: Panel = Depends(get_panel)):
    season, team = find_team(team_id)
    here, name, source = f"/admin/lag/{team_id}", " ".join(name.split()), in_results(season, team_id)
    if same_as:
        return await merge(panel, source["team_name"], same_as)

    if not make_team_id(name) or "/" in name:  # The slash is between the clubs of a player with two
        return panel.go(here, "Fyll i lagets namn.")
    if county not in COUNTIES:
        return panel.go(here, "Välj ett län.")
    if any(plain(other["team_name"]) == plain(name) and other["team_id"] != team_id
           for year in content.current.seasons for other in content.get_entries("teams", year)):
        return panel.go(here, f"Det finns redan ett lag som heter {name}. Är det samma lag väljer du det längst ner på sidan.")
    form = await panel.request.form()
    colors = {part: str(form[part]) for part in PARTS if part in form}
    if pattern not in PATTERNS or not all(re.fullmatch("#[0-9a-f]{6}", color) for color in colors.values()):
        return panel.go(here, "Välj färger till tröjan.")

    known = content.current.facts.get(team_id, {})
    had_colors, shirt = "shirt" in known, new_shirt(known.get("shirt", UNKNOWN), pattern, colors)
    words = {"name": "" if name == source["team_name"] else name, "county": "" if county == source["county"] else county}
    words |= {key: " ".join(text.split()) for key, text in (("short_name", short_name), ("town", town)) if key in form}
    # What is worked out from the name is not something that we know
    if words.get("short_name") == team["short_name"] and "short_name" not in known:
        del words["short_name"]
    facts = known | words | ({"shirt": shirt} if shirt != UNKNOWN else {})
    await save_facts(panel, team_id, facts)
    changed = [text for text, is_changed in (
        (f"heter {name}", name != team["team_name"]), ("har fått en ny tröja", shirt != known.get("shirt", UNKNOWN)),
        (f"hör till {county}", county != team["county"]),
        ("har fått nya uppgifter", any(words.get(key, "") != (known.get(key) or "") for key in ("short_name", "town")
                                       if key in words)),
    ) if is_changed]
    if changed:
        await panel.log(f"{team['team_name']} {listed(changed)}")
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
    """Only what is not in the file, so that a correction there still counts"""
    changes = {key: value for key, value in facts.items() if value != FACTS.get(team_id, {}).get(key, "")}
    if changes != content.current.settings.get("facts", {}).get(team_id, {}):
        await panel.db["settings"].update_one({"_id": "site"}, {"$set": {f"facts.{team_id}": changes}}, upsert=True)
        await content.content_changed(panel.db)


async def merge(panel: Panel, spelling: str, team_id: str):
    """The team called "spelling" is the same as one that we know already"""
    season, team = find_team(team_id)
    name = in_results(season, team_id)["team_name"]
    if both := automation.seasons_with_both(spelling, name):
        return panel.go(f"/admin/lag/{make_team_id(spelling)}",
                        f"{spelling} och {team['team_name']} finns båda i tabellen för {both[0]}, så de är två lag.")
    await automation.same_team(panel.db, spelling, name, panel.user["name"])
    return panel.go(f"/admin/lag/{team_id}", f"{spelling} räknas nu som {team['team_name']}, i alla säsonger.")


@router.post("/lag/{team_id}/namn")
async def add_name(team_id: str, spelling: str = Form("", max_length=60), panel: Panel = Depends(get_panel)):
    """Another way to write the name, in one of the sources"""
    (season, team), spelling = find_team(team_id), " ".join(spelling.split())
    name, here = in_results(season, team_id)["team_name"], f"/admin/lag/{team_id}"
    if not make_team_id(spelling) or "/" in spelling:
        return panel.go(here, "Skriv namnet så som det står i källan.")
    if spelling == name:
        return panel.go(here, f"{spelling} är namnet som tabellerna har redan.")
    if both := automation.seasons_with_both(spelling, name):
        return panel.go(here, f"{spelling} är ett eget lag i tabellen för {both[0]}.")
    await automation.same_team(panel.db, spelling, name, panel.user["name"])
    if not any(spelling in automation.names_in(results) for results in content.current.results.values()):
        await panel.log(f"{spelling} räknas som {team['team_name']}")
    return panel.go(here, f"{spelling} räknas som {team['team_name']}.")


@router.post("/lag/{team_id}/namn/ta-bort")
async def remove_name(team_id: str, spelling: str = Form(), panel: Panel = Depends(get_panel)):
    await automation.forget_spelling(panel.db, spelling, panel.user["name"])
    return panel.go(f"/admin/lag/{team_id}", f"{spelling} är borttaget. Det som redan står i tabellerna är inte ändrat.")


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
        places=places, problem=problem, has_key=bool(buffer.BUFFER_API_KEY),
        has_steps=problem == social_queue.WRONG_KEY or not any(place["choices"] for place in places),
        chosen=next((name for name in series if make_team_id(name) == serie), series[0]),
        teams={name: sorted((team for team in teams if series_name(team) == name),
                            key=lambda team: alphabetical(team["team_name"])) for name in series},
        first_day=f"{season}-01-01", last_day=min(today, date(season, 12, 31)).isoformat(),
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
    here = "/admin/kallor" + (f"?serie={make_team_id(series_name(one))}" if one else "")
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
