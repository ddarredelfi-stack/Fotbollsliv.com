"""
Checks the files in data/. Run these tests after every change there.
"""
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

import content
import season_change

COUNTIES = {
    "Blekinge", "Dalarna", "Gotland", "Gävleborg", "Halland", "Jämtland", "Jönköping", "Kalmar", "Kronoberg",
    "Norrbotten", "Skåne", "Stockholm", "Södermanland", "Uppsala", "Värmland", "Västerbotten", "Västernorrland",
    "Västmanland", "Västra Götaland", "Örebro", "Östergötland",
}


# content.files here, when the tests are collected, is the real files. Inside a test there is also a made-up season.
@pytest.mark.parametrize("season", sorted(content.files.seasons))
class TestSeasons:

    def test_teams(self, season):
        """Every team is there once, with a county"""
        teams = content.get_entries("teams", season)
        assert len({team["team_id"] for team in teams}) == len(teams) > 0
        assert {team["county"] for team in teams} <= COUNTIES
        assert all(team["team_id"] and team["team_name"] == team["team_name"].strip() for team in teams)

    def test_results_add_up(self, season):
        """What one team wins or scores, another team in the same group loses or lets in"""
        teams = content.get_entries("teams", season)
        for group in {(team["division"], team["league_group"]) for team in teams}:
            def total(key):
                return sum(team[key] for team in teams if (team["division"], team["league_group"]) == group)

            assert total("wins") == total("losses"), group
            assert total("goals_for") == total("goals_against"), group
            assert total("draws") % 2 == 0, group
        numbers = ("wins", "draws", "losses", "goals_for", "goals_against")
        assert all(team[key] >= 0 for team in teams for key in numbers)

    def test_top_scorers(self, season):
        """They play in teams that are in the table, and cannot have scored more goals than the whole team"""
        teams = {team["team_name"]: team for team in content.get_entries("teams", season)}
        for player in content.get_entries("players", season):
            clubs = [teams[name] for name in player["team_name"].split("/")]
            assert player["player_name"]
            assert 0 < player["goals"] <= sum(team["goals_for"] for team in clubs)
            assert player["division"] in {team["division"] for team in clubs}


@pytest.mark.parametrize("season", sorted(season_change.CALENDAR))
def test_the_calendar(season):
    """The series are called the same as in the tables, and everything that is said about them has a source"""
    series = season_change.CALENDAR[season]
    assert set(series) <= set(season_change.series_of(season))
    for name, about in series.items():
        assert set(about) <= {"first", "last", "matches", "source"} and about["source"].startswith("https://"), name
        days = [date.fromisoformat(about[key]) for key in ("first", "last") if key in about]
        assert days == sorted(days) and {day.year for day in days} <= {season}, name


def test_a_team_does_not_move():
    """The same name must be the same team in all seasons"""
    counties = {}
    for season in content.files.seasons:
        for team in content.get_entries("teams", season):
            assert counties.setdefault(team["team_name"], team["county"]) == team["county"]


def test_the_data_of_the_pages_is_up_to_date():
    """The site is built with frontend/data/pages.json. If this fails: run python page_data.py"""
    # In a process of its own, without the made-up season
    script = "import page_data; assert page_data.FILE.read_text('utf-8') == page_data.as_text(page_data.answers())"
    subprocess.run([sys.executable, "-c", script], cwd=Path(__file__).parent.parent, check=True)
