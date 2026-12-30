#!/usr/bin/env python3
"""
Reads the tables and top scorers of a season from Swedish Wikipedia, up to LAST_SEASON. The site does it by itself, see
automation.py. This writes them to data/seasons/<year>.json, which is what the site shows until the database has something
newer:

    python import_season.py 2026

Nothing is written unless the numbers add up. Wikipedia does not say which county a Division 2 team is from. It is
taken from the season files that already exist, and the script lists the teams for which you have to fill it in.
"""
import asyncio
import json
import re
import sys
import urllib.parse
from html.parser import HTMLParser
from typing import Optional

import httpx

from config import DATA_DIR

SEASONS_DIR = DATA_DIR / "seasons"
LAST_SEASON = 2026  # The owner does not trust Wikipedia for the results. The seasons after this need another source.

PAGES = {
    "Allsvenskan": "Fotbollsallsvenskan_{year}",
    "Superettan": "Superettan_{year}",
    "Division 1": "Ettan_i_fotboll_för_herrar_{year}",
    "Division 2": "Division_2_i_fotboll_för_herrar_{year}",
}
TABLE_COLUMNS = ["Nr", "Lag", "S", "V", "O", "F", "GM", "IM", "MS", "P"]
PAUSE = 3  # Seconds between the pages. Wikipedia asks scripts to be slow.
USER_AGENT = "football-table-import/1.0"


class PageError(Exception):
    """The page cannot be used. The text is shown in the admin panel."""


class NoTable(PageError):
    """Normal for a season that has not started"""


def page_url(division: str, year: int) -> str:
    return "https://sv.wikipedia.org/wiki/" + urllib.parse.quote(PAGES[division].format(year=year))


async def fetch(client: httpx.AsyncClient, url: str) -> Optional[str]:
    """None if there is no such page"""
    for _ in range(5):
        response = await client.get(url)
        if response.status_code == 404:
            return None
        if response.status_code != 429:  # Too many requests: wait and try again
            response.raise_for_status()
            return response.text
        await asyncio.sleep(max(PAUSE, int(response.headers.get("Retry-After") or 0)))
    raise PageError("Wikipedia har för mycket att göra just nu.")


async def fetch_season(year: int) -> dict[str, str]:
    """The HTML for each division that has a page. The pages of a new season are written one by one in the spring."""
    if year > LAST_SEASON:
        raise PageError(f"Resultaten för {year} hämtas inte från Wikipedia.")
    pages = {}
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
    ) as client:
        for division in PAGES:
            pages[division] = await fetch(client, page_url(division, year))
            await asyncio.sleep(PAUSE)
    return {division: page for division, page in pages.items() if page}


class PageParser(HTMLParser):
    """Collects all tables on a page, as (headings above the table, rows of cells)."""

    def __init__(self, page: str):
        super().__init__()
        self.tables = []
        self.headings = {}  # Level -> text
        self.open_tables = []  # Tables can be inside each other
        self.heading = None  # Level of the heading that is being read
        self.hidden = 0  # Inside a style sheet or a footnote mark
        self.feed(page)

    @property
    def cell(self):
        rows = self.open_tables[-1][1] if self.open_tables else None
        return rows[-1][-1] if rows and rows[-1] else None

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if tag in ("style", "sup"):
            self.hidden += 1
        elif re.fullmatch("h[1-6]", tag):
            self.heading = int(tag[1])
            self.headings = {level: text for level, text in self.headings.items() if level < self.heading}
            self.headings[self.heading] = ""
        elif tag == "table":
            self.open_tables.append((list(self.headings.values()), []))
        elif tag == "tr" and self.open_tables:
            self.open_tables[-1][1].append([])
        elif tag in ("td", "th") and self.open_tables and self.open_tables[-1][1]:
            rowspan = int(attributes.get("rowspan") or 1)
            self.open_tables[-1][1][-1].append({"text": "", "links": [], "rowspan": rowspan})
        elif tag == "a" and self.cell and attributes.get("title"):
            self.cell["links"].append(attributes["title"])

    def handle_endtag(self, tag):
        if tag in ("style", "sup"):
            self.hidden -= 1
        elif re.fullmatch("h[1-6]", tag):
            self.heading = None
        elif tag == "table" and self.open_tables:
            self.tables.append(self.open_tables.pop())

    def handle_data(self, text):
        if self.hidden:
            return
        if self.heading:
            self.headings[self.heading] += text
        elif self.cell:
            self.cell["text"] += text


def repeat_spanning_cells(rows: list) -> list:
    """Players with the same number of goals share one cell for it"""
    open_spans, result = {}, []
    for row in rows:
        cells, full_row = iter(row), []
        while True:
            cell, rows_left = open_spans.get(len(full_row), (None, 0))
            if not rows_left:
                cell = next(cells, None)
                if cell is None:
                    break
                rows_left = cell["rowspan"]
            open_spans[len(full_row)] = (cell, rows_left - 1)
            full_row.append(cell)
        result.append(full_row)
    return result


def tables_with(parser: PageParser, columns: list):
    """The tables that start with these columns. The qualifiers after the season do not count."""
    for headings, rows in parser.tables:
        names = [cell["text"].strip() for cell in rows[0]] if rows else []
        if names[:len(columns)] == columns and not any(heading.startswith("Kval") for heading in headings):
            yield headings, [row for row in repeat_spanning_cells(rows[1:]) if row]


def team_name(cell: dict) -> str:
    """Without the marks for promoted (U), relegated (N) and reigning champions (RM)"""
    return re.sub(r"(\s*\([A-ZÅÄÖ]{1,3}\))+$", "", cell["text"].strip())


def article(cell: dict) -> str:
    """The Wikipedia article that a team links to. The team can be written in several ways, the article cannot."""
    return cell["links"][0] if cell["links"] else team_name(cell)


def group_name(division: str, headings: list) -> str:
    if division == "Division 1":
        return "Ettan Norra" if "Norra" in headings else "Ettan Södra"
    if division == "Division 2":
        return headings[headings.index("Serier") + 1]
    return division


def whole_number(cell: dict) -> int:
    text = cell["text"].strip()
    if not re.fullmatch(r"[+−-]?\d+", text):
        raise PageError(f"Det står ”{text}” där det ska stå ett tal.")
    return int(text.replace("−", "-"))


def read_division(division: str, page: str) -> tuple[list, list]:
    """The teams and the top scorers. Anybody can change the page, so it may look like nothing that we have seen."""
    try:
        return read_page(division, page)
    except (ValueError, IndexError) as error:
        raise PageError("En av tabellerna är uppställd på ett nytt sätt.") from error


def read_page(division: str, page: str) -> tuple[list, list]:
    parser = PageParser(page)
    counties = {
        article(row[0]): row[1]["text"].strip() for _, rows in tables_with(parser, ["Lag", "Län"]) for row in rows
    }

    teams, names = {}, {}
    for headings, rows in tables_with(parser, TABLE_COLUMNS):
        group = group_name(division, headings)
        for row in rows:
            name = team_name(row[1])
            if not name:
                raise PageError("Ett lag i tabellen saknar namn.")
            played, wins, draws, losses, scored, conceded, difference, total = map(whole_number, row[2:10])
            if wins + draws + losses != played or scored - conceded != difference:
                raise PageError(f"Raden för {name} går inte ihop.")
            # Norrland has one table for the spring and one for the autumn, to which the teams bring points
            deducted = 3 * wins + draws - total if "Höst" not in headings else 0
            if deducted < 0:
                raise PageError(f"{name} har {total} poäng, men vinsterna och de oavgjorda matcherna ger färre.")
            names[article(row[1])] = name
            team = teams.setdefault(name, {
                "team_name": name, "division": division, "league_group": group,
                "county": counties.get(article(row[1]), ""),
                "wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0,
            })
            for key, value in zip(["wins", "draws", "losses", "goals_for", "goals_against"],
                                  [wins, draws, losses, scored, conceded]):
                team[key] += value
            if deducted:
                team["deducted"] = deducted
    check_division(division, list(teams.values()))

    scorers = []
    for headings, rows in tables_with(parser, ["Rank", "Spelare", "Lag", "Mål"]):
        for _, player, clubs, goals in rows:
            player_name = player["text"].strip()
            if not player_name:
                raise PageError("En spelare i skytteligan saknar namn.")
            scorers.append({
                "player_name": player_name,
                "team_name": "/".join(names.get(title, title) for title in clubs["links"]),
                "division": division, "league_group": group_name(division, headings),
                "goals": whole_number(goals),
            })
    return list(teams.values()), scorers


def check_division(division: str, teams: list):
    if not teams:
        raise NoTable("Sidan har ingen tabell.")
    for group in {team["league_group"] for team in teams}:
        def total(key):
            return sum(team[key] for team in teams if team["league_group"] == group)

        if total("goals_for") != total("goals_against") or total("wins") != total("losses") or total("draws") % 2:
            raise PageError(f"Målen, vinsterna eller de oavgjorda matcherna i {group} går inte ihop.")


def build_season(year: int, divisions: dict[str, tuple]) -> dict:
    """divisions has the teams and top scorers of each division"""
    teams = [team for division_teams, _ in divisions.values() for team in division_teams]
    scorers = [player for _, division_scorers in divisions.values() for player in division_scorers]
    return {"season": year, "source": [page_url(division, year) for division in divisions],
            "teams": teams, "scorers": scorers}


def add_counties(season: dict, seasons: list[dict]):
    """Not all pages have them, but we may know them from before. The latest of the other seasons wins."""
    known = {team["team_name"]: team["county"] for each in seasons for team in each["teams"] if team["county"]}
    for team in season["teams"]:
        team["county"] = team["county"] or known.get(team["team_name"], "")


def to_json(season: dict) -> str:
    """One line per team and player, so that it is easy to see what an update changed"""
    fields = []
    for key, value in season.items():
        text = json.dumps(value, ensure_ascii=False)
        if isinstance(value, list):
            text = "[\n" + ",\n".join("  " + json.dumps(item, ensure_ascii=False) for item in value) + "\n]"
        fields.append(f'"{key}": {text}')
    return "{\n" + ",\n".join(fields) + "\n}\n"


def main():
    year = int(sys.argv[1])
    print("Reading Wikipedia...")
    try:
        pages = asyncio.run(fetch_season(year))
    except PageError as error:
        raise SystemExit(str(error))
    divisions = {}
    for division in PAGES:
        try:
            if division not in pages:
                raise PageError("Det finns ingen sida än.")
            divisions[division] = read_division(division, pages[division])
        except PageError as error:
            raise SystemExit(f"{division}: {error}")

    season = build_season(year, divisions)
    add_counties(season, [json.loads(path.read_text("utf-8")) for path in sorted(SEASONS_DIR.glob("*.json"))])
    path = SEASONS_DIR / f"{year}.json"
    old = json.loads(path.read_text("utf-8")) if path.exists() else {}
    path.write_text(to_json(old | season), "utf-8")  # The lock and the weights stay in the file
    print(f"Wrote {path}: {len(season['teams'])} teams, {len(season['scorers'])} top scorers")

    missing = [team["team_name"] for team in season["teams"] if not team["county"]]
    if missing:
        print(f"No county for: {', '.join(missing)}")
        print("Fill it in, or change the name of the team if an older season spells it in another way.")


if __name__ == "__main__":
    main()
