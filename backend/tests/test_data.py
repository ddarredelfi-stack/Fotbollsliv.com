"""
Checks the files in data/. Run these tests after every change there.
"""
from datetime import datetime

import pytest

import server

COUNTIES = {
    "Blekinge", "Dalarna", "Gotland", "Gävleborg", "Halland", "Jämtland", "Jönköping", "Kalmar", "Kronoberg",
    "Norrbotten", "Skåne", "Stockholm", "Södermanland", "Uppsala", "Värmland", "Västerbotten", "Västernorrland",
    "Västmanland", "Västra Götaland", "Örebro", "Östergötland",
}


# server.SEASONS here, when the tests are collected, is the real files. Inside a test there is also a made-up season.
@pytest.mark.parametrize("season", sorted(server.SEASONS))
class TestSeasons:

    def test_teams(self, season):
        """Every team is there once, with a county"""
        teams = server.get_entries("teams", season)
        assert len({team["team_id"] for team in teams}) == len(teams) > 0
        assert {team["county"] for team in teams} <= COUNTIES
        assert all(team["team_id"] and team["team_name"] == team["team_name"].strip() for team in teams)

    def test_results_add_up(self, season):
        """What one team wins or scores, another team in the same group loses or lets in"""
        teams = server.get_entries("teams", season)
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
        teams = {team["team_name"]: team for team in server.get_entries("teams", season)}
        for player in server.get_entries("players", season):
            clubs = [teams[name] for name in player["team_name"].split("/")]
            assert player["player_name"]
            assert 0 < player["goals"] <= sum(team["goals_for"] for team in clubs)
            assert player["division"] in {team["division"] for team in clubs}


def test_a_team_does_not_move():
    """The same name must be the same team in all seasons"""
    counties = {}
    for season in server.SEASONS:
        for team in server.get_entries("teams", season):
            assert counties.setdefault(team["team_name"], team["county"]) == team["county"]


def test_blog():
    """What the app needs to show a post"""
    assert len({post["id"] for post in server.BLOG}) == len(server.BLOG)
    for post in server.BLOG:
        assert post["title"] and post["excerpt"] and post["content"]
        datetime.fromisoformat(post["published_at"])


def test_ads():
    """What the app needs to show an ad"""
    assert len({ad["id"] for ad in server.ADS}) == len(server.ADS)
    for ad in server.ADS:
        assert ad["link_url"].startswith("https://") and ad["image_url"].startswith("https://")
