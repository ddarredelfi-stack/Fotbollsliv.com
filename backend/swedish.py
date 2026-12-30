"""Numbers, dates and times the way they are written in Swedish"""
from datetime import date, datetime, timedelta, timezone
from typing import List

from config import STOCKHOLM
from database import now_utc

WORDS = ("noll", "en", "två", "tre", "fyra", "fem", "sex", "sju", "åtta", "nio", "tio", "elva", "tolv")
MONTHS = ("januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september", "oktober", "november",
          "december")
SHORT_MONTHS = ("jan", "feb", "mars", "apr", "maj", "juni", "juli", "aug", "sep", "okt", "nov", "dec")
WEEKDAYS = ("måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag")
SHORT_WEEKDAYS = ("mån", "tis", "ons", "tors", "fre", "lör", "sön")
PLACES = ("etta", "tvåa", "trea", "fyra", "femma", "sexa", "sjua", "åtta", "nia", "tia", "elva", "tolva")
COUNTIES = {  # The ones that are also the name of a town
    "Jönköping": "Jönköpings län", "Kalmar": "Kalmar län", "Stockholm": "Stockholms län", "Uppsala": "Uppsala län",
    "Örebro": "Örebro län",
}


def number(count: int, one: str, many: str) -> str:
    """"1 match" or "3 matcher" """
    return f"{thousands(count)} {one if count == 1 else many}"


def alphabetical(name: str) -> str:
    """To sort by: å, ä and ö are last"""
    return name.lower().translate({ord("å"): "{", ord("ä"): "|", ord("ö"): "}", ord("é"): "e"})


def in_words(count: int, one: str = "en") -> str:
    """"tre", but "13". "one" is "ett" for some words: "ett lag"."""
    return one if count == 1 else WORDS[count] if count < len(WORDS) else thousands(count)


def placed(place: int, of: int) -> str:
    """What comes after "laget kom": "trea", "sist" or "på plats 13" """
    return "sist" if place == of else PLACES[place - 1] if place <= len(PLACES) else f"på plats {place}"


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def listed(names: List[str], most: int = 100) -> str:
    """"AIK, Gais och Örgryte IS", or "AIK, Gais och 7 till" """
    shown, rest = names[:most], len(names) - most
    if rest > 0:
        return f"{', '.join(shown)} och {rest} till"
    return " och ".join(filter(None, [", ".join(shown[:-1]), *shown[-1:]]))


def county_name(county: str) -> str:
    """"Skåne" or "Stockholms län" """
    return COUNTIES.get(county, county)


def in_county(county: str) -> str:
    """"i Skåne", but "på Gotland" since that is an island"""
    return f"{'på' if county == 'Gotland' else 'i'} {county_name(county)}"


def thousands(count: float) -> str:
    return f"{count:,}".replace(",", "\N{NO-BREAK SPACE}")


def decimal(value: float) -> str:
    """"1 192,0" """
    return f"{value:,.1f}".replace(",", "\N{NO-BREAK SPACE}").replace(".", ",")


def local(moment: datetime) -> datetime:
    return moment.astimezone(STOCKHOLM)


def next_time(schedule: dict, after: datetime) -> datetime:
    """The times in a schedule are in Swedish time, also when the clocks change"""
    if "every" in schedule:
        return after + timedelta(minutes=schedule["every"])
    hour, minute = map(int, schedule["at"].split(":"))
    today = local(after).date()
    for day in (today + timedelta(days=n) for n in range(8)):
        moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=STOCKHOLM)
        if moment > after and day.weekday() == schedule.get("weekday", day.weekday()):
            return moment.astimezone(timezone.utc)
    raise ValueError(f"Bad schedule: {schedule}")


def day_of(moment: datetime) -> str:
    """"i dag" or "3 jan", and the year if it is another one and not around the corner"""
    day, today = local(moment).date(), local(now_utc()).date()
    days = (day - today).days
    year = f" {day.year}" if day.year != today.year and abs(days) > 60 else ""
    return {-1: "i går", 0: "i dag", 1: "i morgon"}.get(days) or f"{day.day} {SHORT_MONTHS[day.month - 1]}{year}"


def in_year(year: int) -> str:
    """"i år" or "2026" """
    return "i år" if year == local(now_utc()).year else str(year)


def date_of(day: str) -> str:
    """"3 januari", and the year if it is another one"""
    year, month, number = map(int, day.split("-"))
    return f"{number} {MONTHS[month - 1]}" + (f" {year}" if year != local(now_utc()).year else "")


def first_round(day: date) -> tuple[str, date]:
    """"3–4 april" and the last one of the days. A round that begins on a Saturday goes on until Sunday."""
    last = day + timedelta(days=1) if day.weekday() == 5 else day
    words = f"{last.day} {MONTHS[last.month - 1]}"
    if last != day:
        words = f"{day.day}{'' if day.month == last.month else f' {MONTHS[day.month - 1]}'}–{words}"
    return words, last


def clock(moment: datetime) -> str:
    return f"{local(moment):%H.%M}"


def when(moment: datetime) -> str:
    """"i dag 05.30" or "3 jan 05.30" """
    return f"{day_of(moment)} {clock(moment)}"


def weekday(moment: datetime) -> str:
    """"Söndag 27 december" """
    day = local(moment)
    return f"{capital(WEEKDAYS[day.weekday()])} {day.day} {MONTHS[day.month - 1]}"
