"""The parts of the admin panel for the seasons: the tables, the one that is going on or comes next, when its series
begin, the lock and the older versions"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends

import automation
import content
import season_change
from admin import Panel, PanelError, get_panel, is_on, only_from_the_panel
from automation import JOBS, get_state
from content import division_name, in_text, plain, series_name
from database import now_utc
from season_change import dates_of, series_of, today
from swedish import clock, date_of, day_of, decimal, in_words, listed, number, thousands, when

router = APIRouter(prefix="/admin/tabeller", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])

CAN_REGRET = timedelta(days=14)  # How long there is a button to show the season before again


def find_season(season: int) -> dict:
    if season not in content.current.results:
        raise PanelError(404, "Säsongen finns inte", f"Det finns inga tabeller för {season}.")
    return content.current.results[season]


def divisions_in(season: int) -> Dict[str, List[str]]:
    """"Division 1" -> "Ettan Norra" and "Ettan Södra" """
    found = defaultdict(list)
    for name, division in series_of(season).items():
        found[division].append(name)
    return found


# --- The season that is going on, or the one that comes next ---

@dataclass
class Card:
    """What the page says about it, and what somebody can do"""
    season: int
    status: tuple[str, str, str]
    text: str
    series: List[dict]
    needs_source: bool = False
    has_dates: bool = False  # They can be changed
    without_date: str = ""  # The series that nobody knows when they begin
    changes_by_itself: Optional[bool] = None  # None if there is nothing to choose
    can_show: Optional[int] = None  # The season that the site can show instead
    has_question: bool = False  # Somebody has to answer it before the season can be locked
    can_lock: bool = False
    can_wait: bool = False


def box(division: str, big: str, small: str = "", done: int = 0, of: int = 0) -> dict:
    return {"name": division_name(division), "big": big, "small": small, "done": done, "of": of}


def when_they_begin(season: int) -> List[dict]:
    boxes = []
    for division, names in divisions_in(season).items():
        start = season_change.begins(season, names)["days"]
        last = max(dates_of(season, name).get("last", "") for name in names)
        unknown = [name for name in names if not dates_of(season, name).get("first")]
        boxes.append(box(division, start or "Inget datum", f"{listed(unknown)} saknar datum" if start and unknown
                         else f"Sista omgången {date_of(last).removesuffix(f' {season}')}" if last else ""))
    return boxes


def how_far(season: int, is_beginning: bool) -> List[dict]:
    """The teams that have got their number, and the matches when almost all of them have"""
    boxes = []
    for division, names in divisions_in(season).items():
        so_far = season_change.progress(season)[division]
        played, matches = so_far["played"], so_far["matches"]
        if is_beginning:
            start = season_change.begins(season, names)["days"]
            text = "har fått sitt nummer" if so_far["have_begun"] else f"Börjar {start}" if start else "Har inte börjat än"
            boxes.append(box(division, f"{so_far['have_begun']} av {so_far['teams']}", text, so_far["have_begun"],
                             so_far["teams"]))
        elif so_far["is_complete"]:
            boxes.append(box(division, "Klar", number(played, "match spelad", "matcher spelade")))
        else:
            boxes.append(box(division, f"{thousands(played)} av {thousands(matches)}", "matcher spelade", played,
                             matches))
    return boxes


def countdown(season: int) -> tuple[str, str, str]:
    day, names = season_change.first_day(season), series_of(season)
    if not day:
        return "Inget datum", "warn", "calendar"
    days = (day - today()).days
    if days > 0:
        return "Börjar i morgon" if days == 1 else f"Börjar om {days} dagar", "", "clock"
    is_now = str(today()) <= season_change.begins(season, names)["until"]
    return ("Börjar nu", "", "clock") if is_now else ("Borde ha börjat", "warn", "warning")


def before_it_begins(season: int) -> Card:
    changes = "stay_on" not in content.current.settings
    then = f"Den byter till {season} av sig själv när det första resultatet har kommit." if changes else (
        f"Den byter inte till {season} förrän du säger till.")
    return Card(season, countdown(season), f"Sajten visar slutställningen för {content.default_season()}. {then}",
                when_they_begin(season), needs_source=not automation.has_source(season), has_dates=True,
                without_date=season_change.without_date(season), changes_by_itself=changes)


def while_it_goes_on(season: int) -> Card:
    progress, changed = season_change.progress(season).values(), content.current.settings.get("changed_to") or {}
    teams, have_begun, matches, played = (
        sum(each[key] for each in progress) for key in ("teams", "have_begun", "matches", "played"))
    is_beginning = teams - have_begun > content.A_FEW * teams
    text = [f"{have_begun} av {teams} lag har fått sitt nummer." if have_begun < teams
            else f"Alla {teams} lag har fått sitt nummer."]
    if not is_beginning:
        text.append(f"{thousands(played)} av {thousands(matches)} matcher är spelade.")
        if last := dates_of(season, "Allsvenskan").get("last"):
            text.append(f"Allsvenskans sista omgång {'är' if last >= str(today()) else 'var'} den {date_of(last)}.")
    card = Card(season, ("I gång", "ok", "check"), "", how_far(season, is_beginning), has_dates=True,
                without_date=season_change.without_date(season))
    is_shown = season_change.held_back() != season
    if is_shown and changed.get("season") == season and now_utc() - changed["at"] < CAN_REGRET:
        text.insert(0, f"Sajten bytte till {season} {day_of(changed['at'])} kl. {clock(changed['at'])}.")
        card.can_show = season - 1
    if season_change.is_late_to_end(season):
        card.status, card.can_lock = ("Matcher saknas", "warn", "warning"), True
    card.text = " ".join(text)
    return card


def when_it_is_over(season: int, has_question: bool) -> Card:
    day, series = season_change.lock_day(season), how_far(season, is_beginning=False)
    if has_question:
        text = "Säsongen är slut, men nya tabeller väntar på ditt svar. Den låses först när du har svarat."
        return Card(season, ("Väntar på ditt svar", "warn", "clock"), text, series, has_question=True)
    if not day:
        text = "Säsongen är slut, men den låses inte av sig själv. Lås den när tabellen stämmer."
        return Card(season, ("Inte låst", "warn", "clock"), text, series, can_lock=True)
    status = f"Låses den {date_of(str(day))}" if day > today() else "Låses snart"
    text = "Alla matcher är spelade. Tabellen låses två veckor efter den sista matchen. Rätta det som är fel innan dess."
    return Card(season, (status, "", "clock"), text, series, can_lock=True, can_wait=True)


async def find_card(db) -> Card:
    """The latest season until it is locked, and then the next one"""
    season = max(content.current.started)
    if content.current.is_locked(season):
        card = before_it_begins(season + 1)
    elif content.current.is_over(season):
        card = when_it_is_over(season, await season_change.has_question(db, season))
    else:
        card = while_it_goes_on(season)
    if held_back := season_change.held_back():
        card.can_show, card.changes_by_itself = held_back, None
        card.text = f"Säsongen {held_back} har börjat, men sajten visar {content.default_season()}. {card.text}"
        if card.status[0] == "I gång":
            card.status = "Visas inte", "warn", "pause"
    return card


# --- All the seasons ---

def describe_season(season: int) -> dict:
    results, teams = content.current.results[season], content.get_entries("teams", season)
    is_locked, first = content.current.is_locked(season), content.default_season()
    count, title = number(len(teams), "lag", "lag"), "Slutställning"
    text = [f"{count}.", "Låst med sina vikter." if is_locked else "Inte låst."]
    if season not in content.current.started:
        title, text = "Inte börjat", [f"{count}.", "Visas på sajten när den första matchen är spelad."]
    elif not content.current.is_over(season):
        leagues = in_words(len(content.divisions_of(teams)))
        title, text = f"{count} i {leagues} {'serie' if leagues == 'en' else 'serier'}", []
    if season == first and first < max(content.current.started):
        text.append("Visas först på sajten.")
    if results.get("updated_at") and not is_locked:
        text.append(f"Ändrad {when(results['updated_at'])} av {results['updated_by']}.")
    return {"season": season, "title": title, "text": " ".join(text), "is_locked": is_locked}


@router.get("")
async def seasons(panel: Panel = Depends(get_panel)):
    return await panel.page(
        "seasons.html", "Tabeller", card=await find_card(panel.db), state=await get_state(panel.db, JOBS["tabeller"]),
        seasons=[describe_season(season) for season in sorted(content.current.results, reverse=True)],
        has_source=not automation.lacks_source(),
    )


@router.post("/byt/{state}")
async def change_by_itself(state: str, panel: Panel = Depends(get_panel)):
    """If the site shows a new season as soon as it has begun"""
    if is_on(state):
        await season_change.follow(panel.db, panel.user["name"])
        return panel.go("/admin/tabeller", "Nu byter sajten säsong av sig själv.")
    season = content.default_season()
    await season_change.stay_on(panel.db, season, panel.user["name"])
    return panel.go("/admin/tabeller", f"Sajten visar {season} tills du säger något annat.")


@router.post("/{season}/visa")
async def show_season(season: int, panel: Panel = Depends(get_panel)):
    """The latest one, or the one before that"""
    latest = max(content.current.started)
    if season not in (latest, latest - 1):
        raise PanelError(400, "Det gick inte", f"Sajten kan visa {latest - 1} eller {latest} först.")
    if season == latest:
        await season_change.follow(panel.db, panel.user["name"])
    else:
        await season_change.stay_on(panel.db, season, panel.user["name"])
    return panel.go("/admin/tabeller", f"Sajten visar {season} nu.")


# --- When the series begin and end ---

def first_and_last(dates: dict) -> tuple[str, str]:
    """Empty if nobody knows"""
    return dates.get("first", ""), dates.get("last", "")


@router.get("/{season}/datum")
async def dates_page(season: int, hela: bool = False, panel: Panel = Depends(get_panel)):
    """A division with many series has one row, since they mostly begin on the same day"""
    if season not in content.current.results and season - 1 not in content.current.results:
        raise PanelError(404, "Säsongen finns inte", f"Det finns inga tabeller för {season - 1}.")
    rows, together = [], []
    for division, names in divisions_in(season).items():
        days = [first_and_last(dates_of(season, name)) for name in names]
        if len(names) > 2 and len(set(days)) == 1 and not hela:
            together.append(in_text(division_name(division)))
            name = f"{division_name(division)}, alla {in_words(len(names))} serier"
            rows.append({"key": division, "name": name, "days": days[0], "source": ""})
            continue
        for name, each in zip(names, days):
            in_file = season_change.CALENDAR.get(season, {}).get(name, {})
            is_from_file = any(each) and each == first_and_last(in_file)
            rows.append({"key": name, "name": name, "days": each, "source": in_file["source"] if is_from_file else ""})
    return await panel.page(
        "dates.html", "Tabeller", f"När serierna börjar {season}", back=("Tabeller", "/admin/tabeller"), season=season,
        rows=rows, together=listed(together),
    )


@router.post("/{season}/datum")
async def save_dates(season: int, panel: Panel = Depends(get_panel)):
    form, dates = await panel.request.form(), {}
    here = f"/admin/tabeller/{season}/datum"
    for division, names in divisions_in(season).items():
        for name in names:
            first, last = (str(form.get(f"{key}-{name}", form.get(f"{key}-{division}", "")))
                           for key in ("first", "last"))
            try:
                first, last = (day and date.fromisoformat(day).isoformat() for day in (first, last))
                is_right_year = {day[:4] for day in (first, last) if day} <= {str(season)}
            except ValueError:
                is_right_year = False
            if not is_right_year:
                return panel.go(here, f"Dagarna måste vara under {season}. Inget är ändrat.")
            if first and last and last < first:
                return panel.go(here, f"Den sista omgången i {in_text(name)} kan inte vara före den första. "
                                      "Inget är ändrat.")
            dates[name] = {"first": first, "last": last}
    is_new = await season_change.save_dates(panel.db, season, dates, panel.user["name"])
    return panel.go("/admin/tabeller", "Datumen är sparade." if is_new else "Inget var ändrat.")


# --- One season ---

@router.get("/{season}")
async def season_page(season: int, panel: Panel = Depends(get_panel)):
    results, teams = find_season(season), content.get_entries("teams", season)
    divisions, weights = content.divisions_of(teams), content.current.multipliers_for(season)
    old = panel.db["season_versions"].find({"season": season}, {"results": 0}).sort("replaced_at", -1)
    return await panel.page(
        "season.html", "Tabeller", f"Säsongen {season}", back=("Tabeller", "/admin/tabeller"), season=season,
        teams=[{**team, "series": series_name(team), "words": plain(team["team_name"])} for team in teams],
        series=content.series_in(teams), current=results, versions=await old.to_list(),
        is_over=content.current.is_over(season), is_locked=content.current.is_locked(season),
        weights=listed([f"{in_text(division_name(division))} {decimal(weights[division])}" for division in divisions]),
    )


@router.post("/{season}/las/{state}")
async def lock_season(season: int, state: str, panel: Panel = Depends(get_panel)):
    find_season(season)
    lock, back = is_on(state), f"/admin/tabeller/{season}"
    if not content.current.is_over(season) and not (lock and season_change.is_late_to_end(season)):
        return panel.go(back, f"Säsongen {season} pågår. Den kan låsas när den är slut.")
    if lock == content.current.is_locked(season) and "is_locked" in content.current.results[season]:
        return panel.go(back, f"Säsongen {season} är {'låst' if lock else 'inte låst'}.")
    if not lock:
        was_locked = content.current.is_locked(season)
        await season_change.keep_open(panel.db, season, panel.user["name"])
        return panel.go(back, f"Säsongen {season} är upplåst. Lås den igen när du är klar." if was_locked
                        else f"Säsongen {season} låses inte förrän du säger till.")
    if await season_change.has_question(panel.db, season):
        return panel.go("/admin/godkann", "Svara på frågan om tabellerna först. Sedan går det att låsa säsongen.")
    await season_change.lock(panel.db, season, panel.user["name"])
    return panel.go(back, f"Säsongen {season} är låst.")


@router.post("/{season}/tillbaka/{version_id}")
async def undo(season: int, version_id: str, panel: Panel = Depends(get_panel)):
    if not await automation.undo(panel.db, version_id, panel.user["name"]):
        return panel.go(f"/admin/tabeller/{season}", "Versionen finns inte längre.")
    return panel.go(f"/admin/tabeller/{season}", "Den äldre versionen visas nu. Den förra finns kvar i listan.")
