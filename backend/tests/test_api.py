"""
Backend API Tests for Fotbollsliv API
Tests all API endpoints for tables, top scorers, news and accounts
"""

import time
import unicodedata

import httpx
import pytest

import accounts
import content
import news
import shirts
from conftest import NEW_SEASON, PLAYED_SEASON


class TestRootEndpoint:
    """Test root API endpoint"""
    
    def test_root_returns_success(self, api_client):
        """Test /api/ returns correct response"""
        response = api_client.get("/api/")
        assert response.status_code == 200
        
        data = response.json()
        assert "message" in data
        assert "version" in data
        assert data["message"] == "Fotbollsliv API"
        print(f"Root endpoint OK: {data}")


class TestMarathonTable:
    """Test marathon-table endpoints"""
    
    def test_marathon_table_returns_data(self, api_client):
        """Test /api/marathon-table returns data"""
        response = api_client.get("/api/marathon-table")
        assert response.status_code == 200
        
        data = response.json()
        assert "entries" in data
        assert "total" in data
        assert len(data["entries"]) > 0
        print(f"Marathon table OK: {len(data['entries'])} entries, total: {data['total']}")
        
        # Verify entry structure
        entry = data["entries"][0]
        assert "team_name" in entry
        assert "division" in entry
        assert "weighted_points" in entry
        
    def test_marathon_table_with_season(self, api_client):
        """Test /api/marathon-table with season parameter"""
        response = api_client.get("/api/marathon-table?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["entries"]) > 0
        print(f"Season 2025 data OK: {len(data['entries'])} entries")
        
    def test_marathon_table_pagination(self, api_client):
        """Test /api/marathon-table pagination"""
        response = api_client.get("/api/marathon-table?page=1&per_page=25")
        assert response.status_code == 200
        
        data = response.json()
        assert "page" in data
        assert "total_pages" in data
        assert data["page"] == 1
        print(f"Pagination OK: page {data['page']} of {data['total_pages']}")

    def test_the_pages_together_are_the_whole_table(self, api_client):
        """Every team is on exactly one page"""
        pages = [api_client.get(f"/api/marathon-table?page={page}&per_page=25").json() for page in range(1, 8)]
        ranks = [team["rank"] for page in pages for team in page["entries"]]
        assert ranks == list(range(1, pages[0]["total"] + 1))
        assert [page["total_pages"] for page in pages] == [6] * 7  # Page 7 does not exist and is empty

    def test_ranking(self, api_client):
        """(Wins x 3 + draws) x the multiplier of the division. Goal difference decides between equal teams."""
        teams = api_client.get("/api/marathon-table?season=2025&per_page=200").json()["entries"]
        assert (teams[0]["team_name"], teams[0]["points"], teams[0]["weighted_points"]) == ("Mjällby AIF", 75, 225.0)
        superettan = next(team for team in teams if team["division"] == "Superettan")
        assert (superettan["team_name"], superettan["points"]) == ("Västerås SK", 65)
        assert superettan["weighted_points"] == 162.5
        multipliers = {"Allsvenskan": 3.0, "Superettan": 2.5, "Division 1": 2.0, "Division 2": 1.6}
        assert all(team["weighted_points"] == round(team["points"] * multipliers[team["division"]], 1) for team in teams)
        order = [(-team["weighted_points"], -team["goal_difference"]) for team in teams]
        assert order == sorted(order)

    def test_division_filter(self, api_client):
        """A team keeps its place in the whole country"""
        data = api_client.get("/api/marathon-table?division=Superettan&per_page=200").json()
        assert data["total"] == len(data["entries"]) == 16
        assert {team["division"] for team in data["entries"]} == {"Superettan"}
        assert data["entries"][-1]["rank"] > 16


class TestTopScorers:
    """Test top-scorers endpoint"""
    
    def test_top_scorers_returns_data(self, api_client):
        """Test /api/top-scorers returns data"""
        response = api_client.get("/api/top-scorers")
        assert response.status_code == 200
        
        data = response.json()
        assert "players" in data or "total" in data
        print(f"Top scorers OK: {data.get('total', 'N/A')} players")
        
    def test_top_scorers_with_season(self, api_client):
        """Test /api/top-scorers with season parameter"""
        response = api_client.get("/api/top-scorers?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        print(f"Top scorers 2025 OK")

    def test_ranking(self, api_client):
        """Weighted goals decide, and players with the same number share the place"""
        players = api_client.get("/api/top-scorers?season=2025").json()["players"]
        assert [(p["rank"], p["player_name"], p["weighted_goals"]) for p in players[:3]] == [
            (1, "August Priske", 54.0), (1, "Ibrahim Diabate", 54.0), (3, "Amar Muhsin", 52.5)
        ]
        assert players[0]["matches"] is None  # Wikipedia does not know, and 0 would be wrong

    def test_the_first_ones(self, api_client):
        everybody, first = [api_client.get(f"/api/top-scorers?season=2026{limit}").json() for limit in ("", "&limit=3")]
        assert first["players"] == everybody["players"][:3]
        assert first["total"] == everybody["total"] > 3

    def test_the_team_of_a_player(self, api_client):
        """Somebody who has changed clubs wears the shirt of the one in this division"""
        teams = {team["team_id"]: team for team in content.get_entries("teams", 2026)}
        players = api_client.get("/api/top-scorers?season=2026").json()["players"]
        for player in players:
            team = teams[player["team_id"]]
            assert team["team_name"] in player["team_name"].split("/") and team["division"] == player["division"]
            assert (player["wall"], player["wall_text"]) == (team["wall"], team["wall_text"])

    def test_summary(self, api_client):
        """A player who has changed clubs during the season counts for both"""
        everybody = api_client.get("/api/top-scorers?season=2026").json()
        assert len({player["team_name"] for player in everybody["players"]}) == 37  # "Nordic United/Östers IF" is one
        assert everybody["computed_stats"]["unique_teams"] == 36
        data = api_client.get("/api/top-scorers?season=2025&division=Superettan").json()
        assert data["computed_stats"] == {
            "total_scorers": 11, "total_goals": 144, "unique_teams": 9, "divisions": 1
        }


class TestAds:
    """Test ads endpoint"""
    
    def test_ads_returns_data(self, api_client):
        """Test /api/ads returns data"""
        response = api_client.get("/api/ads")
        assert response.status_code == 200
        
        data = response.json()
        assert "ads" in data
        print(f"Ads OK: {len(data['ads'])} ads")


class TestSeasons:
    """Test seasons endpoint"""
    
    def test_seasons_returns_data(self, api_client):
        """Test /api/seasons returns data"""
        response = api_client.get("/api/seasons")
        assert response.status_code == 200
        
        data = response.json()
        assert "seasons" in data
        print(f"Seasons OK: {len(data['seasons'])} seasons")

    def test_default_season_is_the_latest_one_with_played_matches(self, api_client, play):
        """The app opens on last season until the new one has started"""
        data = api_client.get("/api/seasons").json()
        assert (data["seasons"], data["default_season"]) == ([NEW_SEASON, PLAYED_SEASON, 2025], PLAYED_SEASON)

        play("aik")
        assert api_client.get("/api/seasons").json()["default_season"] == NEW_SEASON

    def test_season_can_be_left_out(self, api_client):
        """Without a season the API uses the default season"""
        assert api_client.get("/api/marathon-table").json()["season"] == PLAYED_SEASON
        assert api_client.get("/api/teams-list").json()["season"] == PLAYED_SEASON

    def test_season_without_data(self, api_client):
        """Gives empty answers, not an error"""
        assert api_client.get("/api/marathon-table?season=1999").json()["entries"] == []
        assert api_client.get("/api/top-scorers?season=1999").json()["players"] == []
        divisions = api_client.get("/api/divisions?season=1999").json()
        assert (divisions["divisions"], divisions["scorer_divisions"]) == ([], [])
        stats = api_client.get("/api/stats?season=1999").json()
        assert (stats["total_teams"], stats["most_goals_team"], stats["weekly_team"]) == (0, None, None)
        assert (stats["climbers"], stats["derby"], stats["county_winners"]) == ([], [], [])


class TestSearchTeams:
    """Test search-teams endpoint"""
    
    def test_search_teams_aik(self, api_client):
        """Test /api/search-teams?q=AIK returns results"""
        response = api_client.get("/api/search-teams?q=AIK")
        assert response.status_code == 200
        
        data = response.json()
        assert "results" in data
        assert "query" in data
        assert data["query"] == "AIK"
        print(f"Search AIK OK: {len(data['results'])} results")
        
    def test_search_teams_mjallby(self, api_client):
        """Test /api/search-teams?q=Mjällby returns results"""
        response = api_client.get("/api/search-teams?q=Mjällby")
        assert response.status_code == 200
        
        data = response.json()
        assert "results" in data
        print(f"Search Mjällby OK: {len(data['results'])} results")

    def test_search_within_a_division(self, api_client):
        """The search respects the division filter in the table"""
        everywhere = api_client.get("/api/search-teams?q=IF&season=2025").json()["total"]
        results = api_client.get("/api/search-teams?q=IF&season=2025&division=Superettan").json()
        assert 0 < results["total"] < everywhere
        assert {team["division"] for team in results["results"]} == {"Superettan"}

    @pytest.mark.parametrize("query, first", [
        ("karl", ["FK Karlskrona", "Karlbergs BK"]),  # The short name starts with it. The best team is first.
        ("malmo", ["Malmö FF", "AFC Malmö", "FC Rosengård"]),  # Without the dots, and then the others in the town
        ("uppsala", ["IK Sirius", "Sunnersta AIF"]),
        ("fbk k", ["FBK Karlstad"]),
        ("  ", []), ("sjuhärad", []),
    ])
    def test_the_best_match_is_first(self, api_client, query, first):
        found = api_client.get("/api/search-teams", params={"q": query}).json()["results"]
        assert [team["team_name"] for team in found][:len(first) or None] == first

    def test_decomposed_letters_match(self, api_client):
        """Some keyboards and pasted texts send "ä" as "a" plus two dots"""
        name = unicodedata.normalize("NFD", "Mjällby")
        assert api_client.get("/api/search-teams", params={"q": name}).json()["total"] == 1

        teams = {"team1": unicodedata.normalize("NFD", "Malmö FF"), "team2": "AIK"}
        assert api_client.get("/api/compare-teams", params=teams).status_code == 200


class TestNews:
    """Test news endpoint"""
    
    def test_news_returns_data(self, api_client):
        """Test /api/news returns data"""
        response = api_client.get("/api/news")
        assert response.status_code == 200
        
        data = response.json()
        assert "items" in data or "news" in data
        print(f"News OK")

    def test_all_sources_newest_first(self, api_client):
        """The three sites write their feeds in different ways"""
        data = api_client.get("/api/news").json()
        assert data["sources"] == [{"name": "Fotbolldirekt"}, {"name": "Bollsvenskan"}, {"name": "SVT Fotboll"}]
        assert [(item["source"], item["summary"]) for item in data["items"]] == [
            ("Bollsvenskan", None), ("SVT Fotboll", "Ren text"), ("Fotbolldirekt", "Mål & assist […]")
        ]
        assert data["items"][0] == {
            "id": "https://example.com/?p=12", "title": "BS: “Vi är bäst i allsvenskan”", "link": "https://example.com/BS",
            "source": "Bollsvenskan", "summary": None, "published": "2026-12-27T11:00:00+00:00", "teams": [],
        }

    def test_the_teams_in_a_headline(self, api_client, network):
        network.feeds["www.svt.se"] = network.feeds["www.svt.se"].replace("SVT: &#8220;Vi är bäst i allsvenskan&#8221;", "Bajen slog AIK")
        data = api_client.get("/api/news").json()
        assert [item["teams"] for item in data["items"]] == [[], ["hammarby-if", "aik"], []]
        assert data["teams"]["aik"]["team_name"] == "AIK" and set(data["teams"]) == {"hammarby-if", "aik"}

    @pytest.mark.parametrize("headline, teams", [
        ("AIK:s nya tränare – Hammarby TFF värvar", ["aik", "hammarby-tff"]),
        ("BP-målvakten klar för Hammarbys rival", ["if-brommapojkarna", "hammarby-if"]),
        ("Kalmar FF:s försäsong: cupgrupp mot Elfsborg", ["kalmar-ff", "if-elfsborg"]),
        ("Ederström om årets lag utan Siriusspelare", ["ik-sirius"]),
        ("Får kontrakt – ex-Häckenprofilen kommer från Finland", ["bk-hacken"]),
        ("Häcken klart för final i damallsvenskan", []),  # The table is for men
        ("Bara en bajenfan kvar i öster", []),  # Not names
        ("Storm över Kalmarsund", []),
    ])
    def test_the_names_of_the_teams(self, headline, teams):
        items = content.with_teams([{"title": headline}], lambda item: item["title"])["items"]
        assert items[0]["teams"] == teams

    @pytest.mark.parametrize("headline, is_ours", [
        ("Fem heta allsvenska talanger pekas ut", True), ("Så blir Superettan 2027", True), ("Superettans omgång ett spelas i april", True), ("Seger för AIK", True),
        ("Stormöte direkt i damallsvenska premiären", False), ("Richarlison lämnar Tottenham", False),
    ])
    def test_only_our_teams_and_leagues(self, api_client, network, headline, is_ours):
        """The news sites write about the rest of the world too"""
        network.feeds["www.svt.se"] = network.feeds["www.svt.se"].replace(
            "SVT: &#8220;Vi är bäst i allsvenskan&#8221;", headline)
        assert (headline in [item["title"] for item in api_client.get("/api/news").json()["items"]]) == is_ours

    @pytest.mark.parametrize("problem", [
        httpx.ConnectError("No connection"),
        httpx.ReadTimeout("Too slow"),
        httpx.Response(503, html="<h1>Service unavailable</h1>"),
        httpx.Response(200, html="<h1>This domain is parked<br></h1>"),
        "<rss><channel><item><title>No date</title><link>https://example.com</link></item></channel></rss>",
    ], ids=["no connection", "timeout", "503", "not a feed", "broken feed"])
    def test_a_source_with_problems(self, api_client, network, problem, monkeypatch):
        """The others are shown, together with the last known news from the one that is down"""
        working, network.feeds["www.svt.se"] = network.feeds["www.svt.se"], problem
        assert [s["name"] for s in api_client.get("/api/news").json()["sources"]] == ["Fotbolldirekt", "Bollsvenskan"]

        network.feeds["www.svt.se"] = working
        monkeypatch.setattr(news, "_news_cached_at", 0.0)
        assert len(api_client.get("/api/news").json()["items"]) == 3

        network.feeds["www.svt.se"] = problem
        monkeypatch.setattr(news, "_news_cached_at", 0.0)
        assert len(api_client.get("/api/news").json()["items"]) == 3

    def test_everything_is_down(self, api_client, network):
        """Gives a text that can be shown to the user, and a new attempt next time"""
        working, network.feeds = network.feeds, dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        response = api_client.get("/api/news")
        assert response.status_code == 503
        assert response.json()["detail"] == "Nyheterna går inte att hämta just nu. Försök igen om en stund."
        assert "cache-control" not in response.headers

        network.feeds = working
        assert api_client.get("/api/news").status_code == 200

    def test_the_sites_are_not_asked_every_time(self, api_client, network):
        """One request per site every ten minutes is enough"""
        for _ in range(3):
            api_client.get("/api/news")
        assert network.feed_calls == 3

    def test_links_can_only_go_to_web_pages(self, api_client, network):
        """The app opens the link, so a hacked feed must not be able to run a script there"""
        feed = network.feeds["www.svt.se"]
        network.feeds["www.svt.se"] = feed.replace("https://example.com/SVT", "javascript:alert(1)")
        items = api_client.get("/api/news").json()["items"]
        assert [item["source"] for item in items] == ["Bollsvenskan", "Fotbolldirekt"]


class TestDivisions:
    """Test divisions endpoint"""
    
    def test_divisions_returns_data(self, api_client):
        """Test /api/divisions returns data"""
        response = api_client.get("/api/divisions?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        print(f"Divisions OK: {data}")
        assert data == {  # From the top down
            "divisions": ["Allsvenskan", "Superettan", "Division 1", "Division 2"],
            "scorer_divisions": ["Allsvenskan", "Superettan", "Division 1"],
            "multipliers": content.MULTIPLIERS,
        }


class TestStats:
    """Test stats endpoint"""
    
    def test_stats_returns_data(self, api_client):
        """Test /api/stats returns data"""
        response = api_client.get("/api/stats?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_teams" in data
        assert "total_goals" in data
        print(f"Stats OK: {data['total_teams']} teams, {data['total_goals']} goals")

    def test_stats_are_correct(self, api_client):
        """Compare with the tables on the pages that the season file comes from"""
        data = api_client.get("/api/stats?season=2025").json()
        assert data["division_counts"] == {"Allsvenskan": 16, "Superettan": 16, "Division 1": 32, "Division 2": 84}
        assert data["division_names"] == ["Allsvenskan", "Superettan", "Division 1", "Division 2"]
        # Rounds x matches per round. Division 2 Norrland has two groups of 7 in the spring and two in the autumn.
        assert data["total_matches"] == 30 * 8 * 4 + 26 * 7 * 5 + 4 * 6 * 7
        assert (data["best_defense_team"]["team_name"], data["best_defense_team"]["goals_against"]) == ("Mjällby AIF", 18)
        assert data["sources"][1] == "https://sv.wikipedia.org/wiki/Superettan_2025"

    def test_new_season(self, api_client):
        """No team can have the best defence before the first match"""
        data = api_client.get(f"/api/stats?season={NEW_SEASON}").json()
        assert (data["season_started"], data["best_defense_team"], data["best_win_pct_team"]) == (False, None, None)

    def test_the_climbers(self, api_client):
        """The teams that have climbed the most since last year, and nobody if there was no last year"""
        climbers = api_client.get("/api/stats?season=2026").json()["climbers"]
        assert [(team["team_name"], team["last_rank"], team["rank"]) for team in climbers] == [
            ("Trelleborgs FF", 99, 8), ("IFK Värnamo", 125, 40), ("Skiljebo SK", 114, 33)]
        for season in (2025, NEW_SEASON):
            assert api_client.get(f"/api/stats?season={season}").json()["climbers"] == []

    def test_the_best_team_in_each_county(self, api_client):
        winners = api_client.get("/api/stats?season=2026").json()["county_winners"]
        assert len(winners) == 21 and winners[0]["county"] == "Uppsala"
        assert [team["rank"] for team in winners] == sorted(team["rank"] for team in winners)
        teams = content.get_entries("teams", 2026)
        for winner in winners:
            in_county = [team["team_id"] for team in teams if team["county"] == winner["county"]]
            assert in_county[0] == winner["team_id"]

    def test_the_derby(self, api_client):
        """Two teams from the same place, next to each other in the table"""
        derby = api_client.get("/api/stats?season=2026").json()["derby"]
        assert [(team["team_name"], team["rank"]) for team in derby] == [("Hammarby IF", 2), ("Djurgårdens IF", 4)]

    def test_weekly_team_is_the_same_all_week(self, api_client, play):
        """Everybody sees the same team, even after new results"""
        before = api_client.get("/api/stats?season=2025").json()
        play("aik", season=2025)
        after = api_client.get("/api/stats?season=2025").json()
        assert before["weekly_team"]["team_name"] == after["weekly_team"]["team_name"]
        assert 1 <= before["week"] <= 53


class TestTeamsList:
    """Test teams-list endpoint"""
    
    def test_teams_list_returns_data(self, api_client):
        """Test /api/teams-list returns data"""
        response = api_client.get("/api/teams-list?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert data["season"] == 2025
        assert [team["rank"] for team in data["teams"]] == list(range(1, 149))
        assert set(data["teams"][0]) == {"team_id", "team_name", "short_name", "rank", "shirt", "wall", "wall_text"}


class TestTeam:
    """Test team endpoint"""

    def test_team_at_the_bottom_of_the_table(self, api_client):
        """Test /api/team with the last team"""
        data = api_client.get("/api/team?name=Bergdalens IK&season=2025").json()
        assert data["team"]["rank"] == 148
        assert data["season"] == 2025

    def test_unknown_team(self, api_client):
        """Test /api/team with a team that does not exist"""
        assert api_client.get("/api/team?name=InvalidTeam").status_code == 404
        assert api_client.get("/api/team?name=Bergdalens IK").status_code == 404  # Only there in 2025


class TestTeamPage:
    """Everything on the page of a team"""

    def test_a_small_club(self, api_client):
        data = api_client.get("/api/teams/skiljebo-sk").json()
        assert (data["season"], data["team"]["team_name"], data["team"]["rank"], data["total"]) == (
            2026, "Skiljebo SK", 33, 148)
        assert data["team"]["last_rank"] == 114
        assert [team["rank"] for team in data["neighbours"]] == [31, 32, 33, 34, 35]
        assert data["ahead_of"] == {"division": "Allsvenskan", "teams": 5}
        assert data["county"] == {"rank": 2, "total": 3}
        assert (data["team"]["town"], data["arena"]) == ("Västerås", "Hamre IP")
        assert [(year["season"], year["rank"]) for year in data["history"]] == [(2026, 33), (2025, 114)]
        assert [(team["team_name"], team["distance"]) for team in data["nearby"]][:1] == [("Västerås SK", 1)]
        distances = [team["distance"] for team in data["nearby"]]
        assert len(distances) == 4 and distances == sorted(distances)

    @pytest.mark.parametrize("season", [2025, 2026])
    def test_every_team_has_a_page(self, api_client, season):
        teams = content.get_entries("teams", season)
        for team in teams:
            data = api_client.get(f"/api/teams/{team['team_id']}?season={season}").json()
            assert (data["season"], data["team"]) == (season, team)
            assert len(data["neighbours"]) == 5 and team in data["neighbours"]
            in_county = [other for other in teams if other["county"] == team["county"]]
            assert data["county"] == {"rank": in_county.index(team) + 1, "total": len(in_county)}
            assert len(data["nearby"]) == 4 and team["team_id"] not in {other["team_id"] for other in data["nearby"]}
            better = [other for other in teams if other["rank"] > team["rank"] and other["multiplier"] > team["multiplier"]]
            assert bool(data["ahead_of"]) == bool(better)
            assert all(player["team_id"] == team["team_id"] for player in data["scorers"])

    def test_a_team_that_has_moved_down(self, api_client):
        """The latest season it had is shown, but it is not in the others"""
        data = api_client.get("/api/teams/bergdalens-ik").json()
        assert (data["season"], data["team"]["rank"], data["ahead_of"]) == (2025, 148, None)
        assert api_client.get("/api/teams/bergdalens-ik?season=2026").status_code == 404

    def test_a_season_that_has_not_started(self, api_client):
        """The team is there, but the page shows how the last season went until there is something new to show"""
        assert api_client.get("/api/teams/aik").json()["season"] == PLAYED_SEASON
        data = api_client.get(f"/api/teams/aik?season={NEW_SEASON}").json()
        assert [year["season"] for year in data["history"]] == [2026, 2025]

    def test_a_club_with_a_new_name(self, api_client):
        """It keeps its history, and links with the old name still work"""
        data = api_client.get("/api/teams/fc-stockholm").json()
        assert [(year["season"], year["rank"]) for year in data["history"]] == [(2026, 10), (2025, 22)]
        old_name = api_client.get("/api/team?name=Stockholm Internazionale&season=2026").json()
        assert old_name["team"]["team_name"] == "FC Stockholm"
        assert api_client.get("/api/teams/Stockholm Internazionale").json() == data

    def test_a_link_with_the_name_of_the_team(self, api_client):
        """The addresses in the first app were like this"""
        page = api_client.get("/api/teams/skiljebo-sk").json()
        assert api_client.get("/api/teams/Skiljebo SK").json() == page
        assert api_client.get("/api/teams/Skiljebo SK?season=2025").json()["season"] == 2025

    @pytest.mark.parametrize("old, team_id", [
        ("helsingborgs-if-superettan", "helsingborgs-if"),
        ("ifk-lidingo-fk-div3-ostra-svealand", "ifk-lidingo"),
        ("ariana-fc-malmo-div1", "afc-malmo"),  # The club has another name now
        ("sleipner", "ik-sleipner"),
        ("stocksund", "ifk-stocksund"),
    ])
    def test_an_address_on_the_old_site(self, api_client, old, team_id):
        assert api_client.get(f"/api/teams/{old}").json()["team"]["team_id"] == team_id

    @pytest.mark.parametrize("name", ["invalid-team", "kosta-if-div3", "aik-atlas", "malmo", "if", "-"])
    def test_unknown_team(self, api_client, name):
        """None of these is one team that we have, so it is better to say so than to guess"""
        assert api_client.get(f"/api/teams/{name}").status_code == 404

    def test_some_teams(self, api_client):
        """The followed teams of somebody. Each one is as in the latest season that it has."""
        data = api_client.get("/api/teams?ids=bergdalens-ik,gais,invalid-team,aik,aik").json()
        assert [(team["team_id"], team["season"]) for team in data["teams"]] == [
            ("gais", 2026), ("aik", 2026), ("bergdalens-ik", 2025)]
        assert data["teams"][1]["look"] == shirts.shirt_of(data["teams"][1])  # So that a browser can draw it
        assert api_client.get("/api/teams?ids=").json() == {"teams": []}


class TestCompareTeams:
    """Test compare-teams endpoint"""
    
    def test_compare_teams_returns_data(self, api_client):
        """Test /api/compare-teams returns data"""
        response = api_client.get("/api/compare-teams?team1=AIK&team2=Malmö%20FF&season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert "team1" in data
        assert "team2" in data
        print(f"Compare teams OK: {data['team1']['team_name']} vs {data['team2']['team_name']}")

    def test_compare_unknown_team(self, api_client):
        """Test /api/compare-teams with a team that does not exist"""
        response = api_client.get("/api/compare-teams?team1=InvalidTeam&team2=AIK&season=2025")
        assert response.status_code == 404
        assert response.json()["detail"] == "Lag 'InvalidTeam' hittades inte"

    @pytest.mark.parametrize("team1, team2, season", [
        ("aik", "malmo-ff", 2026), ("if-sylvia", "malmo-ff", 2025), ("if-sylvia", "fittja-if", None),
    ])
    def test_the_latest_season_with_both_teams(self, api_client, team1, team2, season):
        """IF Sylvia has left the table, and Fittja IF is new in it"""
        response = api_client.get(f"/api/compare-teams?team1={team1}&team2={team2}")
        assert response.status_code == (200 if season else 404)
        assert response.json().get("season") == season


@pytest.mark.usefixtures("open_accounts")
class TestAuth:
    """Test auth endpoints"""

    ACCOUNT = {"email": "test@example.com", "password": "hemligt123", "name": "Test"}

    @pytest.fixture
    def session(self, api_client):
        """The headers of a user who is logged in"""
        api_client.post("/api/auth/register", json=self.ACCOUNT)
        login = api_client.post("/api/auth/login", json=self.ACCOUNT).json()
        return {"X-Session-Token": login["session_token"]}
    
    def test_auth_me_requires_token(self, api_client):
        """Test /api/auth/me requires authentication"""
        response = api_client.get("/api/auth/me")
        # Should return 401 without token
        assert response.status_code == 401
        print("Auth /me correctly requires authentication")
        
    def test_auth_login_endpoint_exists(self, api_client):
        """Test /api/auth/login endpoint exists (don't test with real credentials)"""
        # Just test that endpoint exists - sending invalid credentials
        response = api_client.post(
            "/api/auth/login",
            json={"email": "test@invalid.com", "password": "invalidpass"}
        )
        assert response.status_code == 401
        assert response.json()["detail"] == "Fel e-post eller lösenord"
        print(f"Auth login endpoint exists, returned {response.status_code}")

    def test_register_login_and_follow(self, api_client):
        """The whole way from a new account to following a team"""
        registered = api_client.post("/api/auth/register", json=self.ACCOUNT)
        assert registered.status_code == 200

        login = api_client.post("/api/auth/login", json=self.ACCOUNT).json()
        assert login["user"] == registered.json()["user"]
        assert {**login["user"], "user_id": "..."} == {
            "user_id": "...", "email": "test@example.com", "name": "Test", "followed_teams": []
        }
        headers = {"X-Session-Token": login["session_token"]}

        for _ in range(2):  # Following twice makes no difference
            assert api_client.post("/api/user/follow-team", json={"team_id": "aik"}, headers=headers).status_code == 200
        assert api_client.get("/api/auth/me", headers=headers).json()["followed_teams"] == ["aik"]
        assert api_client.post("/api/user/unfollow-team", json={"team_id": "aik"}, headers=headers).status_code == 200
        assert api_client.get("/api/user/followed-teams", headers=headers).json()["followed_teams"] == []

    def test_follow_unknown_team(self, api_client, session):
        """Only real teams can be followed, also those that have left the table since"""
        def follow(team_id):
            return api_client.post("/api/user/follow-team", json={"team_id": team_id}, headers=session).status_code

        assert follow("no-such-team") == 404
        assert follow("bergdalens-ik") == 200
        assert api_client.get("/api/auth/me", headers=session).json()["followed_teams"] == ["bergdalens-ik"]

    def test_email_is_not_case_sensitive(self, api_client, session):
        """Phones like to begin with a capital letter, and to add a space"""
        login = {"email": " Test@Example.com ", "password": self.ACCOUNT["password"]}
        assert api_client.post("/api/auth/login", json=login).status_code == 200
        same = self.ACCOUNT | {"email": "TEST@example.com"}
        assert api_client.post("/api/auth/register", json=same).status_code == 400

    @pytest.mark.parametrize("change, problem", [
        ({"email": "test@example.com"}, "E-postadressen är redan registrerad"),
        ({"email": "test@example"}, "E-postadressen ser inte rätt ut"),
        ({"email": "två ord@example.com"}, "E-postadressen ser inte rätt ut"),
        ({"password": "1234567"}, "Lösenordet måste ha minst 8 tecken"),
        ({"name": "  "}, "Fyll i namn"),
    ])
    def test_register_errors_are_readable(self, api_client, session, change, problem):
        """The app shows "detail" as it is, so it must always be a text"""
        account = {"email": "ny@example.com", "password": "hemligt123", "name": "Ny"} | change
        response = api_client.post("/api/auth/register", json=account)
        assert (response.status_code, response.json()["detail"]) == (400, problem)

    def test_nothing_in_the_database_can_be_used_to_log_in(self, session, db, call):
        """Neither the password nor the session token is stored"""
        stored = repr([call(db[name].find({}).to_list) for name in ("users", "sessions")])
        assert "test@example.com" in stored
        assert self.ACCOUNT["password"] not in stored
        assert session["X-Session-Token"] not in stored

    def test_wrong_session(self, api_client, session):
        """A token that does not exist"""
        for path in ("auth/me", "user/followed-teams"):
            response = api_client.get(f"/api/{path}", headers={"X-Session-Token": "wrong"})
            assert (response.status_code, response.json()["detail"]) == (401, "Ej inloggad")

    def test_logout(self, api_client, session):
        """Ends this session, but not the one on the user's phone"""
        phone = {"X-Session-Token": api_client.post("/api/auth/login", json=self.ACCOUNT).json()["session_token"]}
        assert api_client.post("/api/auth/logout", headers=session).status_code == 200
        assert api_client.get("/api/auth/me", headers=session).status_code == 401
        assert api_client.get("/api/auth/me", headers=phone).status_code == 200

    def test_session_expires(self, api_client, session, monkeypatch):
        """And the next login works as usual"""
        now = time.time()
        monkeypatch.setattr(accounts.time, "time", lambda: now + accounts.SESSION_SECONDS + 60)
        assert api_client.get("/api/auth/me", headers=session).status_code == 401
        new = {"X-Session-Token": api_client.post("/api/auth/login", json=self.ACCOUNT).json()["session_token"]}
        assert api_client.get("/api/auth/me", headers=new).status_code == 200

    def test_guessing_passwords(self, api_client, session, monkeypatch):
        """After ten wrong passwords not even the right one works for a while"""
        def login(password):
            return api_client.post("/api/auth/login", json=self.ACCOUNT | {"password": password})

        assert [login("fel lösenord").status_code for _ in range(9)] == [401] * 9
        assert login(self.ACCOUNT["password"]).status_code == 200  # Starts over
        assert [login("fel lösenord").status_code for _ in range(11)] == [401] * 10 + [429]
        blocked = login(self.ACCOUNT["password"])
        assert (blocked.status_code, blocked.json()["detail"]) == (
            429, "För många misslyckade försök. Vänta en kvart och försök igen.")
        assert api_client.get("/api/auth/me", headers=session).status_code == 200  # Does not log anybody out

        now = time.time()
        monkeypatch.setattr(accounts.time, "time", lambda: now + accounts.FAILED_LOGIN_SECONDS)
        assert login(self.ACCOUNT["password"]).status_code == 200

    def test_login_without_password(self, api_client):
        """Test /api/auth/login with a missing field"""
        assert api_client.post("/api/auth/login", json={"email": "test@example.com"}).status_code == 422


class TestUserEndpoints:
    """Test user endpoints - require authentication"""
    
    def test_followed_teams_requires_auth(self, api_client):
        """Test /api/user/followed-teams requires authentication"""
        response = api_client.get("/api/user/followed-teams")
        assert response.status_code == 401
        assert api_client.post("/api/user/follow-team", json={"team_id": "aik"}).status_code == 401
        assert api_client.post("/api/user/unfollow-team", json={"team_id": "aik"}).status_code == 401
        print("Followed teams correctly requires authentication")


class TestServer:
    """Test settings that matter in production"""

    def test_what_a_cdn_may_keep(self, api_client, open_accounts):
        """Public data makes the site fast from a CDN. Answers about a user must never end up there."""
        for path in (
            "marathon-table", "top-scorers", "seasons", "divisions", "stats", "news", "blog", "ads", "teams-list",
            "search-teams?q=AIK", "team?name=AIK", "compare-teams?team1=AIK&team2=Gais", "teams?ids=aik", "teams/aik",
        ):
            header = api_client.get(f"/api/{path}").headers["cache-control"]
            # The news sites are not asked more often. Everything else can have been changed in the admin panel.
            assert header.startswith(f"public, max-age=0, s-maxage={600 if path == 'news' else 60}"), path

        account = {"email": "test@example.com", "password": "hemligt123", "name": "Test"}
        api_client.post("/api/auth/register", json=account)
        login = api_client.post("/api/auth/login", json=account)
        headers = {"X-Session-Token": login.json()["session_token"]}
        me = api_client.get("/api/auth/me", headers=headers)
        followed = api_client.get("/api/user/followed-teams", headers=headers)
        nobody = api_client.get("/api/auth/me")
        unknown_team = api_client.get("/api/team?name=InvalidTeam")
        assert [r.status_code for r in (login, me, followed, nobody, unknown_team)] == [200, 200, 200, 401, 404]
        for response in (login, me, followed, nobody, unknown_team):
            assert "cache-control" not in response.headers, response.url

    def test_other_sites_cannot_use_cookies(self, api_client):
        """Test the CORS headers"""
        headers = api_client.get("/api/", headers={"Origin": "https://example.com"}).headers
        assert headers["access-control-allow-origin"] == "*"
        assert "access-control-allow-credentials" not in headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
