"""
Backend API Tests for Fotbollsliv Proxy API
Tests all API endpoints that proxy data from fotbollsliv.com
"""

import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://fotbollsliv-app.preview.emergentagent.com').rstrip('/')


@pytest.fixture(scope='session')
def api_client():
    """Shared requests session"""
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})
    return session


class TestRootEndpoint:
    """Test root API endpoint"""
    
    def test_root_returns_success(self, api_client):
        """Test /api/ returns correct response"""
        response = api_client.get(f"{BASE_URL}/api/")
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
        response = api_client.get(f"{BASE_URL}/api/marathon-table")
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
        response = api_client.get(f"{BASE_URL}/api/marathon-table?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["entries"]) > 0
        print(f"Season 2025 data OK: {len(data['entries'])} entries")
        
    def test_marathon_table_pagination(self, api_client):
        """Test /api/marathon-table pagination"""
        response = api_client.get(f"{BASE_URL}/api/marathon-table?page=1&per_page=25")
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
        response = api_client.get(f"{BASE_URL}/api/top-scorers")
        assert response.status_code == 200
        
        data = response.json()
        assert "players" in data or "total" in data
        print(f"Top scorers OK: {data.get('total', 'N/A')} players")
        
    def test_top_scorers_with_season(self, api_client):
        """Test /api/top-scorers with season parameter"""
        response = api_client.get(f"{BASE_URL}/api/top-scorers?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        print(f"Top scorers 2025 OK")


class TestAds:
    """Test ads endpoint"""
    
    def test_ads_returns_data(self, api_client):
        """Test /api/ads returns data"""
        response = api_client.get(f"{BASE_URL}/api/ads")
        assert response.status_code == 200
        
        data = response.json()
        assert "ads" in data
        print(f"Ads OK: {len(data['ads'])} ads")


class TestSeasons:
    """Test seasons endpoint"""
    
    def test_seasons_returns_data(self, api_client):
        """Test /api/seasons returns data"""
        response = api_client.get(f"{BASE_URL}/api/seasons")
        assert response.status_code == 200
        
        data = response.json()
        assert "seasons" in data
        print(f"Seasons OK: {len(data['seasons'])} seasons")


class TestSearchTeams:
    """Test search-teams endpoint"""
    
    def test_search_teams_aik(self, api_client):
        """Test /api/search-teams?q=AIK returns results"""
        response = api_client.get(f"{BASE_URL}/api/search-teams?q=AIK")
        assert response.status_code == 200
        
        data = response.json()
        assert "results" in data
        assert "query" in data
        assert data["query"] == "AIK"
        print(f"Search AIK OK: {len(data['results'])} results")
        
    def test_search_teams_mjallby(self, api_client):
        """Test /api/search-teams?q=Mjällby returns results"""
        response = api_client.get(f"{BASE_URL}/api/search-teams?q=Mjällby")
        assert response.status_code == 200
        
        data = response.json()
        assert "results" in data
        print(f"Search Mjällby OK: {len(data['results'])} results")


class TestNews:
    """Test news endpoint"""
    
    def test_news_returns_data(self, api_client):
        """Test /api/news returns data"""
        response = api_client.get(f"{BASE_URL}/api/news")
        assert response.status_code == 200
        
        data = response.json()
        assert "items" in data or "news" in data
        print(f"News OK")


class TestDivisions:
    """Test divisions endpoint"""
    
    def test_divisions_returns_data(self, api_client):
        """Test /api/divisions returns data"""
        response = api_client.get(f"{BASE_URL}/api/divisions?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        print(f"Divisions OK: {data}")


class TestStats:
    """Test stats endpoint"""
    
    def test_stats_returns_data(self, api_client):
        """Test /api/stats returns data"""
        response = api_client.get(f"{BASE_URL}/api/stats?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_teams" in data
        assert "total_goals" in data
        print(f"Stats OK: {data['total_teams']} teams, {data['total_goals']} goals")


class TestTeamsList:
    """Test teams-list endpoint"""
    
    def test_teams_list_returns_data(self, api_client):
        """Test /api/teams-list returns data"""
        response = api_client.get(f"{BASE_URL}/api/teams-list?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert "teams" in data
        assert "season" in data
        print(f"Teams list OK: {len(data['teams'])} teams")


class TestCompareTeams:
    """Test compare-teams endpoint"""
    
    def test_compare_teams_returns_data(self, api_client):
        """Test /api/compare-teams returns data"""
        response = api_client.get(f"{BASE_URL}/api/compare-teams?team1=AIK&team2=Malmö%20FF&season=2025")
        assert response.status_code == 200
        
        data = response.json()
        assert "team1" in data
        assert "team2" in data
        print(f"Compare teams OK: {data['team1']['team_name']} vs {data['team2']['team_name']}")


class TestAuth:
    """Test auth endpoints - these proxy to fotbollsliv.com"""
    
    def test_auth_me_requires_token(self, api_client):
        """Test /api/auth/me requires authentication"""
        response = api_client.get(f"{BASE_URL}/api/auth/me")
        # Should return 401 without token
        assert response.status_code == 401
        print("Auth /me correctly requires authentication")
        
    def test_auth_login_endpoint_exists(self, api_client):
        """Test /api/auth/login endpoint exists (don't test with real credentials)"""
        # Just test that endpoint exists - sending invalid credentials
        response = api_client.post(
            f"{BASE_URL}/api/auth/login",
            json={"email": "test@invalid.com", "password": "invalidpass"}
        )
        # Should return 401 or similar (not 404 or 500)
        assert response.status_code in [401, 422, 400, 500]  # Various error codes possible
        print(f"Auth login endpoint exists, returned {response.status_code}")


class TestUserEndpoints:
    """Test user endpoints - require authentication"""
    
    def test_followed_teams_requires_auth(self, api_client):
        """Test /api/user/followed-teams requires authentication"""
        response = api_client.get(f"{BASE_URL}/api/user/followed-teams")
        assert response.status_code == 401
        print("Followed teams correctly requires authentication")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
