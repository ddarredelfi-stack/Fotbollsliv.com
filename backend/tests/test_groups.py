"""The pages for a series, a county and a derby"""
import re

import pytest

import content
import google_numbers
import groups
from conftest import NEW_SEASON, PLAYED_SEASON


def get(api_client, path):
    response = api_client.get(f"/api/{path}")
    assert response.status_code == 200, path
    return response.json()


class TestSeries:

    @pytest.mark.parametrize("slug, season", [("allsvenskan", 2026), ("ettan-sodra-2025", 2025)])
    def test_the_table_is_the_one_of_the_source(self, api_client, slug, season):
        page = get(api_client, f"series/{slug}")
        names = [team["team_name"] for team in content.files.results[season]["teams"] if content.series_name(team) == page["name"]]
        assert [team["team_name"] for team in page["teams"]] == names
        assert (page["season"], page["is_over"], page["is_in_groups"], page["total"]) == (season, True, False, len(groups.ranked_in(season)))
        assert {player["division"] for player in page["scorers"]} == {page["teams"][0]["division"]} and len(page["scorers"]) == 5

    def test_every_team_is_in_one_series(self):
        for season in (2025, 2026):
            teams = [team["team_id"] for slug, (year, _) in groups.series_pages().items() if year == season
                     for team in groups.series_page(slug)["teams"]]
            assert sorted(teams) == sorted(team["team_id"] for team in content.get_entries("teams", season))

    def test_the_one_with_groups(self, api_client):
        """The order of the teams is not the one in the source, so the page has to say that"""
        assert get(api_client, "series/division-2-norrland")["is_in_groups"]

    def test_the_other_pages(self, api_client):
        page = get(api_client, "series/superettan-2025")
        assert page["years"] == [{"season": 2026, "slug": "superettan"}, {"season": 2025, "slug": "superettan-2025"}]
        assert len(page["others"]) == 9 and all(other["slug"] in groups.series_pages() for other in page["others"])

    def test_the_address_when_a_new_season_begins(self, api_client, play):
        """The latest one has no year, and the one before gets a year. Links with the year of the latest one work too."""
        assert not any(season == NEW_SEASON for season, _ in groups.series_pages().values())
        play("aik")
        pages = groups.series_pages()
        assert pages["allsvenskan"][0] == NEW_SEASON and pages[f"allsvenskan-{PLAYED_SEASON}"][0] == PLAYED_SEASON
        page = get(api_client, f"series/allsvenskan-{NEW_SEASON}")
        assert (page["slug"], page["season"], page["is_over"], page["total"]) == ("allsvenskan", NEW_SEASON, False, 1)
        assert page["teams"][0]["team_name"] == "AIK"

    @pytest.mark.parametrize("slug", ["x", "allsvenskan-1999", "division-3-skane", "-2026"])
    def test_unknown_series(self, api_client, slug):
        assert api_client.get(f"/api/series/{slug}").status_code == 404


class TestCounties:

    def test_the_teams_of_a_county(self, api_client):
        page = get(api_client, "counties/skane")
        assert page["county"] == "Skåne" and {team["county"] for team in page["teams"]} == {"Skåne"}
        ranks = [team["rank"] for team in page["teams"]]
        assert ranks == sorted(ranks) and len(ranks) == 20
        ids = {team["team_id"] for team in page["teams"]}
        assert page["scorers"] and {player["team_id"] for player in page["scorers"]} <= ids
        assert page["derbies"] and all({team["team_id"] for team in derby["teams"]} & ids for derby in page["derbies"])
        assert "skane" not in [other["slug"] for other in page["others"]]

    def test_one_team_is_not_enough(self, api_client):
        assert "gotland" not in groups.counties() and api_client.get("/api/counties/gotland").status_code == 404


class TestDerbies:

    def test_what_a_derby_is(self, api_client):
        answer = get(api_client, "derbies")
        series = {team["team_id"]: content.series_name(team) for team in content.get_entries("teams", PLAYED_SEASON)}
        assert len(answer["derbies"]) == len({derby["slug"] for derby in answer["derbies"]}) == 82
        for derby in answer["derbies"]:
            one, other = derby["teams"]
            assert series[one["team_id"]] == series[other["team_id"]] == derby["series"]
            assert derby["distance"] <= content.NEARBY and one["rank"] < other["rank"]

    def test_the_page(self, api_client):
        page = get(api_client, "derbies/aik-djurgardens-if")
        assert [team["short_name"] for team in page["teams"]] == ["Djurgården", "AIK"]
        assert page["series"] == {"name": "Allsvenskan", "slug": "allsvenskan"}
        assert page["counties"] == [{"county": "Stockholm", "slug": "stockholm"}]
        assert [year["season"] for year in page["history"]] == [2026, 2025]
        assert page["history"][0]["ranks"] == [team["rank"] for team in page["teams"]]
        assert page["others"] and page["slug"] not in [derby["slug"] for derby in page["others"]]

    def test_a_team_that_was_not_in_the_table(self):
        history = [groups.derby_page(derby["slug"])["history"] for derby in groups.derbies_in(PLAYED_SEASON)]
        assert any(None in year["ranks"] for years in history for year in years)

    def test_every_derby_has_a_page(self):
        for derby in groups.derbies_in(PLAYED_SEASON):
            assert groups.derby_page(derby["slug"])["slug"] == derby["slug"]

    def test_the_other_order(self, api_client):
        assert get(api_client, "derbies/djurgardens-if-aik")["slug"] == "aik-djurgardens-if"

    def test_not_in_the_same_series(self, api_client):
        """The site goes on to the page where any two teams can be compared"""
        assert get(api_client, "derbies/malmo-ff-aik") == {"compare": ["aik", "malmo-ff"]}

    @pytest.mark.parametrize("slug", ["x", "aik", "aik-aik", "aik-unknown", "-", "aik-"])
    def test_unknown_derby(self, api_client, slug):
        assert api_client.get(f"/api/derbies/{slug}").status_code == 404
        assert api_client.get(f"/api/share/derby/{slug}.jpg").status_code == 404

    def test_when_only_one_of_them_has_played(self, play):
        play("aik")
        page = groups.derby_page("aik-djurgardens-if")
        assert (page["season"], page["is_over"]) == (NEW_SEASON, False)
        assert [(team["team_id"], team["rank"]) for team in page["teams"]] == [("aik", 1), ("djurgardens-if", None)]
        assert [(year["season"], None in year["ranks"]) for year in page["history"]] == [(NEW_SEASON, True), (2026, False), (2025, False)]

    def test_the_picture(self, api_client):
        response = api_client.get("/api/share/derby/aik-djurgardens-if.jpg")
        assert response.status_code == 200 and response.content.startswith(b"\xff\xd8") and len(response.content) < 200_000

    def test_when_two_teams_are_compared(self, api_client):
        """The search engines should only have one page about the two of them"""
        for other, derby in (("djurgardens-if", "aik-djurgardens-if"), ("malmo-ff", None)):
            assert get(api_client, f"compare-teams?team1=aik&team2={other}")["derby"] == derby


class TestAllPages:

    def test_the_pages_of_a_team(self, api_client):
        for team in content.get_entries("teams", PLAYED_SEASON):
            pages = groups.pages_about(team, PLAYED_SEASON)
            assert pages["series"]["slug"] in groups.series_pages()
            assert pages["county"] in groups.counties() or team["county"] == "Gotland"
            assert all(team["team_id"] in derby["slug"] and team["short_name"] in derby["names"] for derby in pages["derbies"])
        assert len(get(api_client, "teams/aik")["pages"]["derbies"]) == 3

    def test_the_pages_of_a_team_that_has_left(self):
        """It has a page for its series in its latest season, and no derbies any more"""
        ids = {team["team_id"] for team in content.get_entries("teams", 2026)}
        team = next(team for team in content.get_entries("teams", 2025) if team["team_id"] not in ids)
        pages = groups.pages_about(team, 2025)
        assert pages["series"]["slug"].endswith("-2025") and pages["derbies"] == []

    def test_the_pages_of_a_team_that_waits_for_its_first_season(self):
        team = content.get_entries("teams", NEW_SEASON)[0]
        assert groups.pages_about(team, NEW_SEASON)["series"] is None

    def test_the_search_engines_get_them(self, api_client):
        pages = re.findall(r"<loc>http://testserver/((?:serie|lan|derby)/.*?|derbyn)</loc>", api_client.get("/sitemap.xml").text)
        assert pages == groups.every_page() and len(pages) == len(set(pages)) == 20 + 20 + 1 + 82
        assert all(re.fullmatch("[a-z0-9/-]+", page) for page in pages)

    def test_what_the_panel_calls_them(self):
        assert all(google_numbers.is_ours(page) for page in groups.every_page())
        names = [google_numbers.about_page(page)["name"] for page in (
            "serie/ettan-sodra-2025", "lan/skane", "derby/aik-djurgardens-if", "derbyn")]
        assert names == ["Ettan Södra 2025", "Lagen i Skåne", "AIK mot Djurgården", "Alla derbyn"]
        assert not any(map(google_numbers.is_ours, ("serie/x", "lan/gotland", "derby/x", "derby/djurgardens-if-aik")))
