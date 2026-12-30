"""What we know about the clubs, apart from their results: what they are called, where they are and how they are dressed"""
import json
import re
import unicodedata
from math import asin, cos, radians, sin, sqrt
from typing import List

from config import DATA_DIR

# Team id -> what we know, and the web pages that it is from. All of it can be changed in the admin panel, except the id of
# the club. A new team gets the next one, see recognize.py, and nobody else ever gets it.
FACTS = json.loads((DATA_DIR / "teams.json").read_text("utf-8"))

CLUB = {"aif", "aik", "bk", "fc", "ff", "fk", "gif", "goif", "if", "ifk", "ik", "is", "sk"}
WITH_THE_SURNAME = {"Al", "Ben", "De", "El", "Van", "Von", "Farah", "Voelkerling"}

WOMEN = re.compile(r"\b(dam|elitettan|n?wsl)", re.IGNORECASE)
LEAGUES = re.compile(r"\b(allsvensk|superettans?\b|ettans?\b|svenska cupens?\b|division [1-7]\b)", re.IGNORECASE)
# What can be written together with a name: "Häckens", "AIK:s" and "Häckenprofilen", but "Kalmarsund" is something else
ENDING = (r"(?:s|:s)?(?:(?:anfallar|back|fans|ikon|kapten|lagkapten|legend|mittback|mittfältar|målvakt|profil|spelar|stjärn"
          r"|support|talang|tränar|ytter)\w*)?(?!\w)")


def make_slug(text: str) -> str:
    """"Örgryte IS" becomes "orgryte-is", which can be an address"""
    ascii_text = unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def short_name(name: str) -> str:
    """What to have on the back of the shirt until somebody has chosen something better: "Tyresö FF" is "Tyresö" """
    return " ".join(word for word in name.split() if word.lower() not in CLUB) or name


def surname(player: str) -> str:
    first, *names = player.split() or [""]
    if len(names) > 1 and names[0] in WITH_THE_SURNAME:
        return " ".join(names)
    return names[-1] if names else first


def distance(one: List[float], other: List[float]) -> float:
    """In kilometres, between two pairs of latitude and longitude"""
    (lat1, lon1), (lat2, lon2) = (map(radians, place) for place in (one, other))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def teams_in(headline: str, names: dict[str, str]) -> List[str]:
    """The ids of the teams that a headline is about, first the one that is mentioned first. "names" has every name of
    every team, and its id. The table is for men, so nothing is found in the news about the women's teams."""
    if not names or WOMEN.search(headline):
        return []
    longest_first = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    found = re.findall(rf"(?<!\w)({longest_first})(?={ENDING})", headline)
    return list(dict.fromkeys(names[name] for name in found))


def is_about_the_leagues(headline: str) -> bool:
    """Without a team, like "Fem heta allsvenska talanger". The news sites also write about the rest of the world."""
    return bool(LEAGUES.search(headline)) and not WOMEN.search(headline)
