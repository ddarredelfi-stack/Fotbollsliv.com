"""
Backend API Tests for Fotbollsliv Proxy API
Tests all API endpoints that proxy data from fotbollsliv.com
"""

import unicodedata

import httpx
import pytest

import fake_source
import server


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
        assert api_client.get("/api/seasons").json()["default_season"] == fake_source.PLAYED_SEASON

        play("team_0001")
        assert api_client.get("/api/seasons").json()["default_season"] == fake_source.THIS_YEAR

    def test_season_can_be_left_out(self, api_client):
        """Without a season the API uses the default season"""
        assert api_client.get("/api/marathon-table").json()["season"] == fake_source.PLAYED_SEASON
        assert api_client.get("/api/teams-list").json()["season"] == fake_source.PLAYED_SEASON

    def test_seasons_when_the_source_is_down(self, api_client, network):
        """The season picker still works when the source is down"""
        network.source_error = httpx.ConnectError("down")
        response = api_client.get("/api/seasons")
        assert response.status_code == 200
        assert response.json()["seasons"] == [fake_source.THIS_YEAR, fake_source.THIS_YEAR - 1]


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


class TestDivisions:
    """Test divisions endpoint"""
    
    def test_divisions_returns_data(self, api_client):
        """Test /api/divisions returns data"""
        response = api_client.get("/api/divisions?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        print(f"Divisions OK: {data}")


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

    def test_stats_does_not_change_the_cached_table(self, api_client):
        """Collecting all teams used to add them to the cached first page"""
        first_page = "/api/marathon-table?season=2025&per_page=200"
        total = api_client.get("/api/stats?season=2025").json()["total_teams"]
        assert total > 1000
        assert len(api_client.get(first_page).json()["entries"]) == 200
        assert api_client.get("/api/stats?season=2025").json()["total_teams"] == total

    def test_weekly_team_is_the_same_all_week(self, api_client, play):
        """Everybody sees the same team, even after new results"""
        before = api_client.get("/api/stats?season=2025").json()
        play("team_0001", season=2025)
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
        assert "teams" in data
        assert "season" in data
        print(f"Teams list OK: {len(data['teams'])} teams")


class TestTeam:
    """Test team endpoint"""

    def test_team_at_the_bottom_of_the_table(self, api_client):
        """The team page used to look among the first 800 teams only"""
        data = api_client.get("/api/team?name=Testlag 690&season=2025").json()
        assert data["team"]["rank"] > 1000
        assert data["season"] == 2025

    def test_unknown_team(self, api_client):
        """Test /api/team with a team that does not exist"""
        assert api_client.get("/api/team?name=InvalidTeam").status_code == 404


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


class TestAuth:
    """Test auth endpoints - these proxy to fotbollsliv.com"""
    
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
        account = {"email": "test@example.com", "password": "hemligt", "name": "Test"}
        assert api_client.post("/api/auth/register", json=account).status_code == 200

        login = api_client.post("/api/auth/login", json=account).json()
        assert login["user"]["name"] == "Test"
        headers = {"X-Session-Token": login["session_token"]}

        assert api_client.post("/api/user/follow-team", json={"team_id": "team_0005"}, headers=headers).status_code == 200
        assert api_client.get("/api/auth/me", headers=headers).json()["followed_teams"] == ["team_0005"]
        assert api_client.post("/api/user/unfollow-team", json={"team_id": "team_0005"}, headers=headers).status_code == 200
        assert api_client.get("/api/user/followed-teams", headers=headers).json()["followed_teams"] == []

    def test_register_errors_are_readable(self, api_client):
        """The app shows "detail" as it is, so it must always be a text"""
        account = {"email": "test@example.com", "password": "hemligt", "name": "Test"}
        api_client.post("/api/auth/register", json=account)
        taken = api_client.post("/api/auth/register", json=account)
        assert (taken.status_code, taken.json()["detail"]) == (400, "E-postadressen är redan registrerad")

        short = api_client.post("/api/auth/register", json={**account, "email": "ny@example.com", "password": "123"})
        assert (short.status_code, short.json()["detail"]) == (422, "Registrering misslyckades")

    def test_login_without_password(self, api_client):
        """Test /api/auth/login with a missing field"""
        assert api_client.post("/api/auth/login", json={"email": "test@example.com"}).status_code == 422


class TestUserEndpoints:
    """Test user endpoints - require authentication"""
    
    def test_followed_teams_requires_auth(self, api_client):
        """Test /api/user/followed-teams requires authentication"""
        response = api_client.get("/api/user/followed-teams")
        assert response.status_code == 401
        print("Followed teams correctly requires authentication")


class TestSourceDown:
    """The data source can be down for a long time. That must never look like a crash or like a logout."""

    @pytest.mark.parametrize("error", [
        httpx.ConnectError("No connection"),
        httpx.ReadTimeout("Too slow"),
        httpx.Response(503, html="<h1>Service unavailable</h1>"),
        httpx.Response(404, html="<h1>Deployment not found</h1>"),
        httpx.Response(200, html="<h1>This domain is parked</h1>"),
        httpx.Response(500, json={"detail": "Internal error"}),
    ], ids=["no connection", "timeout", "503", "404 page", "parked page", "500"])
    def test_every_endpoint_explains_the_problem(self, api_client, network, error):
        """All endpoints give 503 and a text that can be shown to the user"""
        network.source_error = error
        headers = {"X-Session-Token": "a-valid-token"}
        responses = [api_client.get(f"/api/{path}", headers=headers) for path in (
            "marathon-table", "top-scorers", "ads", "divisions", "news", "blog", "stats", "teams-list",
            "search-teams?q=AIK", "team?name=AIK", "compare-teams?team1=AIK&team2=IFK", "auth/me", "user/followed-teams",
        )]
        responses.append(api_client.post("/api/auth/login", json={"email": "a@example.com", "password": "x"}))
        responses.append(api_client.post("/api/user/follow-team", json={"team_id": "team_0001"}, headers=headers))
        for response in responses:
            assert response.status_code == 503, response.url
            assert response.json()["detail"] == server.SOURCE_DOWN

    def test_last_known_data_is_served(self, api_client, network, expire_cache):
        """What has been fetched once stays available"""
        table = api_client.get("/api/marathon-table?season=2025").json()
        expire_cache()
        network.source_error = httpx.ConnectError("down")
        network.source_calls = 0
        for _ in range(3):
            response = api_client.get("/api/marathon-table?season=2025")
            assert (response.status_code, response.json()) == (200, table)
        assert network.source_calls == 1  # Does not wait for a dead source on every request

    def test_fresh_data_when_the_source_is_back(self, api_client, network, expire_cache, play):
        """Old data is replaced as soon as the source answers again"""
        api_client.get("/api/marathon-table?season=2025")
        expire_cache()
        network.source_error = httpx.ConnectError("down")
        api_client.get("/api/marathon-table?season=2025")
        network.source_error = None
        matches = play("team_0001", season=2025)["matches_played"]
        assert api_client.get("/api/marathon-table?season=2025").json()["entries"][0]["matches_played"] == matches


class TestServer:
    """Test settings that matter in production"""

    def test_cache_has_a_limit(self, api_client, monkeypatch):
        """Anybody can invent new parameters, so the cache must not grow forever"""
        monkeypatch.setattr(server, "CACHE_MAX_ENTRIES", 5)
        for page in range(1, 12):
            assert api_client.get(f"/api/marathon-table?season=2025&page={page}").status_code == 200
        assert len(server._cache) == 5

    def test_calling_itself_is_refused(self, api_client):
        """Happens if UPSTREAM_API_URL points to the address where this API is published"""
        assert api_client.get("/api/news", headers={"X-Fotbollsliv-Proxy": "1"}).status_code == 508

    def test_requests_to_the_source_are_marked(self, api_client, network, monkeypatch):
        """The mark is what makes it possible to recognise a loop"""
        seen = []
        real = network.handle_async_request

        async def spy(request):
            seen.append(request.headers.get("X-Fotbollsliv-Proxy"))
            return await real(request)

        monkeypatch.setattr(network, "handle_async_request", spy)
        api_client.get("/api/news")
        assert seen == ["1"]

    def test_other_sites_cannot_use_cookies(self, api_client):
        """Test the CORS headers"""
        headers = api_client.get("/api/", headers={"Origin": "https://example.com"}).headers
        assert headers["access-control-allow-origin"] == "*"
        assert "access-control-allow-credentials" not in headers


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
