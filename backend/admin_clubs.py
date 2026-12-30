"""
The parts of the admin panel for the clubs behind the teams: how to find one, what it has been called, which other ones it
belongs together with, and what has happened to one that is not in the new tables. register.py says how it is saved.
"""
from collections import defaultdict
from typing import Dict, List, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form

import automation
import content
import questions
import recognize
from admin import Panel, PanelError, get_panel, only_from_the_panel
from clubs import make_slug, short_name
from content import id_now, in_text, make_team_id, plain, series_name
from questions import tables_of
from recognize import name_now, no_link, on_the_back, problem_with
from register import gone, link_key, merged
from swedish import alphabetical, county_name, listed, placed

router = APIRouter(prefix="/admin", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])

CLOSEST = 3  # New teams to choose between when one is missing


# --- To find a team ---

def every_team() -> List[dict]:
    """Each in the latest season that it was in: first those in the latest table, and then the ones that are gone"""
    latest = {}
    for season in sorted(content.current.seasons, reverse=True):
        for team in content.get_entries("teams", season):
            latest.setdefault(team["team_id"], {**team, "season": season})
    return list(latest.values())


def is_here(team: dict) -> bool:
    return team["season"] == max(content.current.seasons)


def find_team(team_id: str) -> tuple[int, dict]:
    """A team, and the latest season that it was in. The address can be from before the club changed its name."""
    found = content.latest_entry(team_id)
    if not found:
        raise PanelError(404, "Laget finns inte", "Det finns inget lag på den adressen. Sök upp det i listan.")
    return found


def in_results(season: int, team_id: str) -> dict:
    """As the source has it"""
    ids = content.current.seasons[season]["ids"]
    return next(team for team in content.current.results[season]["teams"] if ids[team["team_name"]] == team_id)


def names_in_sources() -> Dict[str, List[str]]:
    """Team id -> what it is called in the tables, and the other ways to write it"""
    names = defaultdict(list)
    for season in sorted(content.current.seasons, reverse=True):
        for name, team_id in content.current.seasons[season]["ids"].items():
            names[team_id].append(name)
    for each in content.current.settings.get("spellings", []):
        names[make_team_id(each["name"])].append(each["spelling"])
    return names


def add_words(teams: List[dict]) -> List[dict]:
    """"words" is what somebody can write to find each of them, "former" what the club has been called, and "names" all of
    its names, also one that begins next season"""
    in_sources, register, found = names_in_sources(), content.current.register, []
    for team in teams:
        former = register.former(team["team_id"])
        names = [team["team_name"], team["short_name"], name_now(team["team_id"]), *(each.name for each in former)]
        words = [*names, team["town"] or "", *in_sources[team["team_id"]],
                 *(name for each in former for name in (each.name, each.short_name))]
        found.append({**team, "words": plain(" ".join(dict.fromkeys(words))), "former": [each.name for each in former],
                      "names": [*map(plain, names)]})
    return found


def find_teams(words: str) -> List[dict]:
    """The one with exactly that name first"""
    wanted = plain(one_line(words))
    found = [team for team in add_words(every_team()) if wanted in team["words"]]
    return sorted(found, key=lambda team: (
        wanted not in team["names"], alphabetical(team["team_name"])))


def for_the_search(teams: List[dict]) -> List[list]:
    """What the browser needs to give suggestions while somebody is writing"""
    return [[team["team_id"], team["team_name"], series_of(team), team["shirt"], team["words"], team["former"]]
            for team in add_words(teams)]


def series_of(team: dict) -> str:
    """"Division 2 Norrland", and which year it was if the team is gone"""
    return series_name(team) if is_here(team) else f"{series_name(team)} {team['season']}"


def describe(team: dict) -> str:
    """The most important thing about a team in a list"""
    register, team_id = content.current.register, team["team_id"]
    if link := register.merged.get(team_id):
        return f"Gick ihop med {name_now(link['new'])} inför {link['season']}"
    if former := register.former(team_id):
        return f"Hette {former[0].name} till och med {former[0].until}"
    if club := content.current.facts.get(team_id, {}).get("second_team_of"):
        return f"Andralag till {name_now(club)}"
    return ", ".join(filter(None, [series_of(team), county_name(team["county"])]))


# --- What the page of a team says about the club ---

def about_club(team: dict) -> dict:
    team_id, register, seasons = team["team_id"], content.current.register, content.current.seasons
    used = [name for season in sorted(seasons, reverse=True)
            for name, each in seasons[season]["ids"].items() if each == team_id]
    addresses = [*(name.team_id for name in reversed(register.names_of(team_id))),
                 *(each for each in register.spellings if register.now(each) == team_id)]
    return {
        "id": content.current.club_id(team_id), "name": name_now(team_id), "names": names_of_club(team),
        "first_seasons": first_seasons(team_id), "related": related_to(team_id),
        "others": sorted((other for other in every_team() if other["team_id"] != team_id),
                         key=lambda other: alphabetical(other["team_name"])),
        "used": list(dict.fromkeys(used)), "addresses": list(dict.fromkeys(addresses)),
        "spellings": [each for each in content.current.settings.get("spellings", [])
                      if make_team_id(each["name"]) == team_id],
        "question": next((each for each in questions.find_team_questions() if team_id in each.team_ids), None),
    }


def short_name_now(team: dict) -> str:
    """On the shirt with the name of today. Two teams with the same short name have their whole names there."""
    known = content.current.facts.get(team["team_id"], {}).get("short_name")
    is_same = team["team_name"] == name_now(team["team_id"])
    return known or (team["short_name"] if is_same else on_the_back(team["team_id"]))


def names_of_club(team: dict) -> List[dict]:
    """The latest first, with the seasons that it had each of them"""
    register, team_id, seasons = content.current.register, team["team_id"], content.current.seasons
    latest, last = max(seasons), max(season for season, data in seasons.items() if team_id in data["ids"].values())
    now, rows = register.name_in(team_id, latest), []
    for name in [register.names_of(team_id)[-1], *register.former(team_id)]:
        is_today, status = not name.until, None
        until = last if is_today and (name.since or 0) <= last < latest else name.until
        if (name.since or 0) > latest:
            status = (f"Börjar gälla {name.since}", "warn", "clock")
        elif name == now:
            status = ("Används nu", "ok", "check") if last == latest else ("Senaste namnet", "", "check")
        rows.append({
            "name": name_now(team_id) if is_today else name.name, "years": years_between(name.since, until),
            "short_name": short_name_now(team) if is_today else name.short_name, "status": status,
            "link": name.link, "until": name.until, "seasons": sorted({*seasons, name.until}, reverse=True) if name.link else [],
        })
    return rows


def years_between(since: Optional[int], until: Optional[int]) -> str:
    if since and until:
        return f"Bara {since}" if since == until else f"{since} till och med {until}"
    return f"Från och med {since}" if since else f"Till och med {until}" if until else "Alla säsonger"


def first_seasons(team_id: str) -> List[int]:
    """The ones that a new name can begin in, the latest first"""
    seasons, since = content.current.seasons, content.current.register.names_of(team_id)[-1].since or 0
    return [season for season in range(max(seasons) + 1, min(seasons), -1) if season > since]


def related_to(team_id: str) -> List[dict]:
    """The other teams of the club, and the clubs that have gone together with it. "path" is where that is saved."""
    register, facts = content.current.register, content.current.facts
    link, club = register.merged.get(team_id), facts.get(team_id, {}).get("second_team_of")
    found = [(link["new"], f"Gick ihop inför {link['season']}", path_of(link))] if link else []
    found += [(each["old"], f"Gick in i klubben inför {each['season']}", path_of(each)) for each in register.joined(team_id)]
    found += [(club, "Det här är andralaget", f"facts.{team_id}.second_team_of")] if club else []
    found += [(each, "Andralag", f"facts.{each}.second_team_of") for each, known in facts.items()
              if known.get("second_team_of") and id_now(known["second_team_of"]) == team_id and id_now(each) == each]
    return [{"team": entry[1], "text": text, "path": path} for each, text, path in found
            if (entry := content.latest_entry(each))]


def path_of(link: dict) -> str:
    return f"links.{link_key(link['old'], link['season'])}"


# --- To change it ---

def one_line(text: str) -> str:
    return " ".join(text.split())


def is_name(text: str) -> bool:
    return bool(make_slug(text)) and "/" not in text  # The slash is between the clubs of a player with two


@router.post("/lag/{team_id}/nytt-namn")
async def give_new_name(team_id: str, new_name: str = Form("", max_length=60), new_short_name: str = Form("", max_length=20),
                        season: str = Form(""), panel: Panel = Depends(get_panel)):
    """The club is called something else from a season on. It keeps its history and those who follow it."""
    team_id, name = find_team(team_id)[1]["team_id"], one_line(new_name)
    here, old, key = f"/admin/lag/{team_id}", name_now(team_id), f"{team_id}-{season}"
    if not is_name(name):
        return panel.go(here, "Skriv det nya namnet.")
    if make_slug(name) == team_id:
        return panel.go(here, f"{name} är bara en annan stavning. Ändra Namn på sajten i stället.")
    if season not in map(str, first_seasons(team_id)):
        return panel.go(here, "Välj från vilken säsong laget heter så.")
    if key in content.current.register.links:
        return panel.go(here, f"Du har redan sagt vad som hände med laget inför {season}. Ta bort det först.")
    link = recognize.renamed(team_id, make_slug(name), name, one_line(new_short_name), int(season))
    if problem := problem_with(key, link):
        return panel.go(here, problem)
    await recognize.save(panel.db, f"links.{key}", link)
    await panel.log(f"{old} heter {name} från {season}")
    return panel.go(f"/admin/lag/{id_now(team_id)}", f"Klart. {old} heter {name} från {season}.")


def find_link(team_id: str, key: str) -> Optional[dict]:
    """What says that the club had another name before"""
    keys = [name.link for name in content.current.register.names_of(team_id) if name.link]
    return content.current.register.links[key] if key in keys else None


NO_LINK = "Namnet är redan borttaget."


@router.post("/lag/{team_id}/gammalt-namn")
async def change_old_name(team_id: str, link: str = Form(""), old_name: str = Form("", max_length=60), until: str = Form(""),
                          old_short_name: str = Form("", max_length=20), panel: Panel = Depends(get_panel)):
    """What it was called, and when that ended"""
    team_id, name = find_team(team_id)[1]["team_id"], one_line(old_name)
    here, saved = f"/admin/lag/{team_id}", find_link(team_id, link)
    if not saved:
        return panel.go(here, NO_LINK)
    if not is_name(name):
        return panel.go(here, "Skriv vad laget hette.")
    if until not in map(str, [*content.current.seasons, saved["season"] - 1]):
        return panel.go(here, "Välj den sista säsongen med det gamla namnet.")
    changed = {**saved, "old_name": name, "old_short_name": one_line(old_short_name) or short_name(name),
               "season": int(until) + 1}
    if changed == saved:
        return panel.go(here, "Inget var ändrat.")
    if problem := problem_with(link, changed):
        return panel.go(here, problem)
    await recognize.save(panel.db, f"links.{link}", changed)
    text = f"{name_now(team_id)} hette {name} till och med {until}"
    await panel.log(text)
    return panel.go(here, f"Klart. {text}.")


@router.post("/lag/{team_id}/gammalt-namn/ta-bort")
async def remove_old_name(team_id: str, link: str = Form(""), panel: Panel = Depends(get_panel)):
    """Then it is two clubs again, if both names have been in the tables"""
    team_id = find_team(team_id)[1]["team_id"]
    saved = find_link(team_id, link)
    if not saved:
        return panel.go(f"/admin/lag/{team_id}", NO_LINK)
    old, new = saved["old_name"], name_now(team_id) if id_now(saved["new"]) == team_id else saved["new_name"]
    await recognize.save(panel.db, f"links.{link}", no_link(link))
    await panel.log(f"{old} och {new} räknas inte längre som samma klubb")
    left = [each for each in dict.fromkeys(map(id_now, (saved["new"], saved["old"]))) if each in content.current.ids]
    here = f"/admin/lag/{team_id if team_id in left else left[0]}"
    return panel.go(here, f"Klart. {old} och {new} är två olika lag." if len(left) > 1 else
                    f"Klart. Laget heter {name_now(left[0])}.")


@router.post("/lag/{team_id}/hor-ihop")
async def put_together(team_id: str, other: str = Form(""), how: str = Form(""), panel: Panel = Depends(get_panel)):
    """A second team, or two clubs that have become one. There is more to choose for them, on a page of its own."""
    teams = {team["team_id"]: team for team in every_team()}
    team = teams[find_team(team_id)[1]["team_id"]]
    here, chosen = f"/admin/lag/{team['team_id']}", teams.get(other)
    if not chosen or chosen is team:
        return panel.go(here, "Välj det andra laget.")
    if how == "merged":
        if is_here(team) and is_here(chosen):
            names = listed([team["team_name"], chosen["team_name"]])
            return panel.go(here, f"{names} finns båda i {tables_of(team['season'])}, så de är två lag.")
        old, new = (chosen, team) if is_here(team) else (team, chosen)
        return panel.go(f"{questions.page_about(old)}?{urlencode({'vad': 'ihop', 'lag': new['team_id']})}")
    if how not in ("second", "first"):
        return panel.go(here, "Välj hur lagen hör ihop.")
    second, club = (chosen, team) if how == "second" else (team, chosen)
    if id_now(content.current.facts.get(club["team_id"], {}).get("second_team_of") or "") == second["team_id"]:
        return panel.go(here, f"{club['team_name']} är andralag till {second['team_name']}. Ta bort det först.")
    await recognize.save(panel.db, f"facts.{second['team_id']}.second_team_of", recognize.id_to_save(club["team_id"]))
    text = f"{second['team_name']} är andralag till {club['team_name']}"
    await panel.log(text)
    return panel.go(here, f"Klart. {text}.")


@router.post("/lag/{team_id}/hor-ihop/ta-bort")
async def take_apart(team_id: str, path: str = Form(""), panel: Panel = Depends(get_panel)):
    team = find_team(team_id)[1]
    here = f"/admin/lag/{team['team_id']}"
    found = next((each for each in related_to(team["team_id"]) if each["path"] == path), None)
    if not found:
        return panel.go(here, "Det är redan borttaget.")
    await recognize.save(panel.db, path, no_link(path.removeprefix("links.")) if path.startswith("links.") else "")
    text = f"{listed([team['team_name'], found['team']['team_name']])} hör inte längre ihop"
    await panel.log(text)
    return panel.go(here, f"Klart. {text}.")


@router.post("/lag/{team_id}/namn")
async def add_spelling(team_id: str, spelling: str = Form("", max_length=60), panel: Panel = Depends(get_panel)):
    """Another way to write the name, in one of the sources"""
    (season, team), spelling = find_team(team_id), one_line(spelling)
    team_id, name, register = team["team_id"], in_results(season, team["team_id"])["team_name"], content.current.register
    here, slug = f"/admin/lag/{team_id}", make_slug(spelling)
    other = id_now(slug)
    if not is_name(spelling):
        return panel.go(here, "Skriv namnet så som det står i källan.")
    if spelling == name:
        return panel.go(here, f"{spelling} är namnet som tabellerna har redan.")
    if other == team_id and spelling in [each.name for each in register.former(team_id)]:
        return panel.go(here, f"{spelling} är ett namn som laget har haft. Det känns igen ändå.")
    if other != team_id:
        if slug in register.spellings:
            return panel.go(here, f"{spelling} räknas redan som {name_now(other)}. Ta bort det där först.")
        if slug != other:
            return panel.go(here, f"{spelling} är ett namn som {name_now(other)} har haft.")
        both = [year for year, data in content.current.seasons.items() if {other, team_id} <= set(data["ids"].values())]
        if both:
            return panel.go(here, f"{spelling} är ett eget lag i tabellen för {max(both)}.")
        if link := register.merged.get(other):
            return panel.go(here, f"{spelling} är en egen klubb, som gick ihop med {name_now(link['new'])}.")
        if other in register.clubs:
            return panel.go(here, f"{spelling} är en egen klubb, som har haft flera namn.")
    await automation.same_team(panel.db, spelling, name, panel.user["name"])
    if not any(spelling in automation.names_in(results) for results in content.current.results.values()):
        await panel.log(f"{spelling} räknas som {team['team_name']}")
    return panel.go(here, f"{spelling} räknas som {team['team_name']}.")


@router.post("/lag/{team_id}/namn/ta-bort")
async def remove_spelling(team_id: str, spelling: str = Form(), panel: Panel = Depends(get_panel)):
    await automation.forget_spelling(panel.db, spelling, panel.user["name"])
    return panel.go(f"/admin/lag/{team_id}", f"{spelling} är borttaget. Det som redan står i tabellerna är inte ändrat.")


# --- A team that is not in the new tables ---

ANSWERED = "Frågan är redan besvarad, eller ersatt av en nyare."


def find_gone_team(team_id: str) -> Optional[dict]:
    """As it was in its last season. None if it is in the latest table, for example because somebody has just said that it
    is one of the teams there."""
    find_team(team_id)
    return next((team for team in every_team() if team["team_id"] == id_now(team_id) and not is_here(team)), None)


def is_asked_about(team: dict) -> bool:
    """Otherwise it was somebody else who began to talk about it"""
    return team["team_id"] in [each["team_id"] for each in recognize.missing_teams()]


def seasons_after(team: dict) -> List[int]:
    """When it can have happened. A team that was relegated can have changed its name, or gone into another club, later."""
    first = team["season"] + 1
    return [first] if is_asked_about(team) else [*range(first, max(content.current.seasons) + 2)]


def could_be(team: dict) -> List[dict]:
    """The new teams that it is most likely to have something to do with. "away" is how far it is between them."""
    here = {each["team_id"]: each for each in every_team() if is_here(each)}
    guess = recognize.guesses().get(team["team_id"])
    found = sorted(recognize.candidates(team, team["season"] + 1),
                   key=lambda each: not guess or each.team["team_id"] != guess.team["team_id"])  # It is not always the closest
    return [{**here[each.team["team_id"]], "away": how_far(each)} for each in found if each.team["team_id"] in here][:CLOSEST]


def how_far(found: recognize.Candidate) -> str:
    if found.is_from_same_town:
        return "samma\N{NO-BREAK SPACE}ort"
    if found.kilometres is None:
        return ""
    return f"{max(1, round(found.kilometres))}\N{NO-BREAK SPACE}km\N{NO-BREAK SPACE}bort"


@router.get("/godkann/lag/{team_id}")
async def missing_team(team_id: str, vad: str = "", lag: str = "", panel: Panel = Depends(get_panel)):
    """What has happened to it? The answer can be about one of the teams that are new, or about any other."""
    team = find_gone_team(team_id)
    if not team:
        return panel.go("/admin/godkann", ANSWERED)
    others = [each for each in every_team() if each["team_id"] != team["team_id"]]
    new, tables = could_be(team), tables_of(max(content.current.seasons))
    chosen = [{**each, "away": ""} for each in others
              if each["team_id"] == lag and lag not in [near["team_id"] for near in new]]
    area, back = ("Godkänn", ("Godkänn", "/admin/godkann")) if is_asked_about(team) else (
        "Lag och tröjor", (team["team_name"], f"/admin/lag/{team['team_id']}"))
    came = f"{placed(*recognize.place_in_series(team, team['season']))} i {in_text(series_name(team))} {team['season']}"
    return await panel.page(
        "missing.html", area, questions.question_about(team), back=back, team=team, what=vad, other=lag,
        lead=f"Kom {came}. Finns inte i {tables}.", tables=tables, new=new, seasons=seasons_after(team),
        picks=[{**each, "series": series_of(each)} for each in [*new, *chosen]], everybody=for_the_search(others),
    )


@router.post("/godkann/lag/{team_id}")
async def answer_about_missing_team(team_id: str, what: str = Form(""), other: str = Form(""), another: str = Form(""),
                                    season: str = Form(""), followers: bool = Form(False), years: bool = Form(False),
                                    panel: Panel = Depends(get_panel)):
    team = find_gone_team(team_id)
    if not team:
        return panel.go("/admin/godkann", ANSWERED)
    team_id, here, was_asked, seasons = team["team_id"], questions.page_about(team), is_asked_about(team), seasons_after(team)
    first = int(season) if season in map(str, seasons) else seasons[0]
    if what == "borta":
        link = gone(recognize.id_to_save(team_id), seasons[0])
    elif what in ("namn", "ihop"):
        found, problem = chosen_team(team, other, another)
        if found:
            link = (merged(*map(recognize.id_to_save, (team_id, found["team_id"])), first, followers, years) if what == "ihop"
                    else recognize.renamed(team_id, found["team_id"], found["team_name"], "", first))
            problem = problem_with(link_key(link["old"], first), link)
        if problem:
            chosen = {"lag": found["team_id"] if found else other}
            return panel.go(f"{here}?{urlencode({'vad': what} | chosen)}", problem)
    else:
        return panel.go(here, "Välj vad som har hänt med laget.")
    message = await questions.say_what_happened(panel.db, team, link, panel.user["name"])
    return panel.go("/admin/godkann" if was_asked else f"/admin/lag/{id_now(team_id)}", message)


def chosen_team(team: dict, other: str, words: str) -> tuple[Optional[dict], str]:
    """Another team, or what is wrong. Without JavaScript somebody has written a name, and not chosen anything."""
    if not words.strip():
        found = [each for each in every_team() if each["team_id"] == other and other != team["team_id"]]
    else:
        found = [each for each in find_teams(words) if each["team_id"] != team["team_id"]]
        wanted = plain(one_line(words))
        found = [each for each in found if wanted in each["names"]] or found
    if len(found) == 1:
        return found[0], ""
    if found:
        return None, f"Det kan vara {listed([each['team_name'] for each in found], 5)}. Skriv hela namnet."
    return None, "Inget lag heter eller har hetat så." if words.strip() else "Välj vilket lag det är."
