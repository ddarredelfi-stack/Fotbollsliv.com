"""
Tests the import from Wikipedia on small pages that are built in the same way as the real ones.
"""
import json
import sys

import pytest

import import_season


def table(columns, rows):
    """Cells are texts, or (attributes, text)"""
    cells = [cell if isinstance(cell, tuple) else ("", cell) for row in rows for cell in row]
    html = "".join(f"<th>{column}</th>" for column in columns)
    for row in rows:
        html += "</tr><tr>" + "".join(f"<td {attributes}>{text}</td>" for attributes, text in cells[:len(row)])
        cells = cells[len(row):]
    return f'<table class="wikitable sortable"><tr>{html}</tr></table>'


def link(name, article=None):
    return f'<a href="/wiki/x" title="{article or name}">{name}</a>'


def standings(*rows):
    """(team, played, wins, draws, losses, scored, conceded, points)"""
    cells = []
    for place, (team, *numbers, scored, conceded, points) in enumerate(rows, 1):
        difference = f"{scored - conceded:+d}".replace("-", "−")
        cells.append([str(place), team, *map(str, numbers), str(scored), str(conceded), difference, str(points)])
    return table(import_season.TABLE_COLUMNS, cells)


# Like Wikipedia, with article titles that are not the same as the names
AIK, GAIS = link("AIK", "AIK Fotboll"), link("Gais")


ALLSVENSKAN = f"""
<h1>Fotbollsallsvenskan</h1>
<h2>Lag och arenor</h2>
{table(["Lag", "Län", "Ort"], [[AIK, "Stockholm", "Solna"], [GAIS, "Västra Götaland", "Göteborg"], []])}
<h2>Tabeller</h2>
<h3>Poängtabell</h3>
{standings((AIK + " (RM)", 2, 1, 1, 0, 3, 1, 4), (GAIS + " (N)", 2, 0, 1, 1, 1, 3, 1))}
<h2>Kval till Allsvenskan</h2>
{standings(("Kvallaget", 2, 2, 0, 0, 5, 0, 6), ("Andra kvallaget", 2, 0, 0, 2, 0, 5, 0))}
<h2>Statistik</h2>
<h3>Skytteligan</h3>
{table(["Rank", "Spelare", "Lag", "Mål<sup>[16]</sup>"], [
    [('rowspan="2"', "1"), link("Anna Ek"), GAIS, ('rowspan="2"', "2")],
    [link("Bo Al", "Bo Al (fotbollsspelare)"), AIK + GAIS],
    ["3", link("Cia Ask"), AIK, "1"],
])}
<h3>Assistligan</h3>
{table(["Rank", "Spelare", "Lag", "Assist"], [["1", "Någon annan", GAIS, "9"]])}
"""


def test_tables_and_top_scorers():
    """The marks after the names go away, and so do the play-offs and the assists"""
    teams, scorers = import_season.read_division("Allsvenskan", ALLSVENSKAN)
    common = {"division": "Allsvenskan", "league_group": "Allsvenskan"}
    assert teams == [
        {"team_name": "AIK", **common, "county": "Stockholm",
         "wins": 1, "draws": 1, "losses": 0, "goals_for": 3, "goals_against": 1},
        {"team_name": "Gais", **common, "county": "Västra Götaland",
         "wins": 0, "draws": 1, "losses": 1, "goals_for": 1, "goals_against": 3},
    ]
    assert scorers == [
        {"player_name": "Anna Ek", "team_name": "Gais", **common, "goals": 2},
        {"player_name": "Bo Al", "team_name": "AIK/Gais", **common, "goals": 2},
        {"player_name": "Cia Ask", "team_name": "AIK", **common, "goals": 1},
    ]


DIVISION_2 = f"""
<h1>Division 2</h1>
<h2>Serier</h2>
<h3>Norrland</h3>
<h4>Vår</h4>
<h5>Poängtabeller</h5>
<h6>Norra</h6>
{standings(("Bodens BK", 2, 2, 0, 0, 4, 1, 6), ("IFK Luleå", 2, 0, 0, 2, 1, 4, 0)).replace("Lag", "Lag<sup>[2]</sup>")}
<h4>Höst</h4>
<h6>Uppflyttning</h6>
{standings(("Bodens BK", 1, 1, 0, 0, 2, 0, 9), ("IFK Luleå", 1, 0, 0, 1, 0, 2, 2))}
<h3>Norra Svealand</h3>
<h4>Poängtabell</h4>
{standings(("Falu BS", 1, 0, 1, 0, 1, 1, 1), ("FC Gute", 1, 0, 1, 0, 1, 1, 1))}
"""


def test_division_2_norrland():
    """The spring and the autumn are added up. The points that a team brings from the spring must not count twice."""
    teams, _ = import_season.read_division("Division 2", DIVISION_2)
    assert [(t["team_name"], t["league_group"], t["wins"], t["losses"], t["goals_for"]) for t in teams] == [
        ("Bodens BK", "Norrland", 3, 0, 6), ("IFK Luleå", "Norrland", 0, 3, 1),
        ("Falu BS", "Norra Svealand", 0, 0, 1), ("FC Gute", "Norra Svealand", 0, 0, 1),
    ]


def test_county_from_an_earlier_season():
    """The page for Division 2 has no counties"""
    earlier = [{"teams": [{"team_name": "Bodens BK", "county": county}]} for county in ("Fel", "Norrbotten", "")]
    pages = {"Allsvenskan": ALLSVENSKAN, "Division 2": DIVISION_2}
    divisions = {division: import_season.read_division(division, page) for division, page in pages.items()}
    season = import_season.build_season(2026, divisions)
    import_season.add_counties(season, earlier)
    assert [team["county"] for team in season["teams"]] == ["Stockholm", "Västra Götaland", "Norrbotten", "", "", ""]
    assert season["source"][0] == "https://sv.wikipedia.org/wiki/Fotbollsallsvenskan_2026"
    assert json.loads(import_season.to_json(season)) == season


def test_deducted_points():
    """A team can lose points off the pitch"""
    page = ALLSVENSKAN.replace("<td >+2</td><td >4</td>", "<td >+2</td><td >1</td>")
    teams, _ = import_season.read_division("Allsvenskan", page)
    assert {team["team_name"]: team.get("deducted") for team in teams} == {"AIK": 3, "Gais": None}


@pytest.mark.parametrize("right, wrong, problem", [
    ("<td >1</td><td >1</td><td >0</td>", "<td >2</td><td >1</td><td >0</td>", "Raden för AIK går inte ihop"),
    ("<td >+2</td><td >4</td>", "<td >+2</td><td >5</td>", "AIK har 5 poäng, men"),
    ("<td >3</td><td >1</td><td >+2</td>", "<td >4</td><td >1</td><td >+3</td>", "i Allsvenskan går inte ihop"),
    ("<th>Nr</th>", "<th>Plats</th>", "ingen tabell"),
    ("<td >+2</td><td >4</td>", "<td >+2</td><td >4*</td>", "Det står ”4\\*” där det ska stå ett tal"),
    (f"<td >{AIK} (RM)</td>", "<td > (RM)</td>", "Ett lag i tabellen saknar namn"),
    (f"<td >{link('Cia Ask')}</td>", "<td ></td>", "En spelare i skytteligan saknar namn"),
    (f"<td >{link('Cia Ask')}</td>", "", "uppställd på ett nytt sätt"),
])
def test_refuses_numbers_that_are_wrong(right, wrong, problem):
    """Wikipedia can be wrong for a moment, for example when somebody has updated only one of two teams"""
    assert right in ALLSVENSKAN
    with pytest.raises(import_season.PageError, match=problem):
        import_season.read_division("Allsvenskan", ALLSVENSKAN.replace(right, wrong))


def test_a_season_that_needs_another_source(no_source, network, monkeypatch, tmp_path):
    """The script says no before it has asked for anything"""
    monkeypatch.setattr(import_season, "SEASONS_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["import_season.py", "2027"])
    with pytest.raises(SystemExit, match="Resultaten för 2027 hämtas inte från Wikipedia."):
        import_season.main()
    assert (network.wikipedia_calls, list(tmp_path.iterdir())) == (0, [])
