"""
Backend API Tests for Fotbollsliv Push Notification Endpoints
Tests the new notification system for following teams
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


class TestNotificationRegister:
    """Test POST /api/notifications/register endpoint"""
    
    def test_register_push_token_success(self, api_client):
        """Test registering a push token with team_ids returns success"""
        response = api_client.post(
            f"{BASE_URL}/api/notifications/register",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_001]",
                "team_ids": ["AIK", "Malmö FF"]
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        assert "message" in data
        print(f"Register push token OK: {data}")
        
    def test_register_push_token_empty_teams(self, api_client):
        """Test registering a push token with empty team_ids"""
        response = api_client.post(
            f"{BASE_URL}/api/notifications/register",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_002]",
                "team_ids": []
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        print(f"Register with empty teams OK: {data}")


class TestNotificationUpdateTeams:
    """Test POST /api/notifications/update-teams endpoint"""
    
    def test_update_notification_teams_success(self, api_client):
        """Test updating notification team preferences"""
        # First register a token
        api_client.post(
            f"{BASE_URL}/api/notifications/register",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_003]",
                "team_ids": ["AIK"]
            }
        )
        
        # Then update the teams
        response = api_client.post(
            f"{BASE_URL}/api/notifications/update-teams",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_003]",
                "team_ids": ["AIK", "Djurgårdens IF", "Hammarby"],
                "enabled": True
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        print(f"Update teams OK: {data}")
        
    def test_disable_notifications(self, api_client):
        """Test disabling notifications for a token"""
        response = api_client.post(
            f"{BASE_URL}/api/notifications/update-teams",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_003]",
                "team_ids": [],
                "enabled": False
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ok"
        print(f"Disable notifications OK: {data}")


class TestNotificationCheckUpdates:
    """Test POST /api/notifications/check-updates endpoint"""
    
    def test_check_updates_with_teams(self, api_client):
        """Test checking for team updates"""
        response = api_client.post(
            f"{BASE_URL}/api/notifications/check-updates",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_004]",
                "team_ids": ["AIK", "Malmö FF"]
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert "updates" in data
        assert isinstance(data["updates"], list)
        print(f"Check updates OK: {len(data['updates'])} updates found")
        
    def test_check_updates_empty_teams(self, api_client):
        """Test checking updates with no teams returns message"""
        response = api_client.post(
            f"{BASE_URL}/api/notifications/check-updates",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_005]",
                "team_ids": []
            }
        )
        assert response.status_code == 200
        
        data = response.json()
        assert "updates" in data
        assert "message" in data
        assert data["message"] == "Inga lag att bevaka"
        print(f"Empty teams check OK: {data['message']}")


class TestNotificationSendPush:
    """Test POST /api/notifications/send-push endpoint"""
    
    def test_send_push_notifications(self, api_client):
        """Test triggering push notifications - returns sent count"""
        response = api_client.post(f"{BASE_URL}/api/notifications/send-push")
        assert response.status_code == 200
        
        data = response.json()
        assert "sent" in data
        assert isinstance(data["sent"], int)
        print(f"Send push OK: {data['sent']} notifications sent, {data.get('total_registrations', 0)} registrations")


class TestStatsEndpoint:
    """Test GET /api/stats returns dynamic computed stats"""
    
    def test_stats_returns_dynamic_data(self, api_client):
        """Test /api/stats returns total_teams, total_goals, division_counts"""
        response = api_client.get(f"{BASE_URL}/api/stats?season=2025")
        assert response.status_code == 200
        
        data = response.json()
        # Test dynamic computed stats
        assert "total_teams" in data
        assert "total_goals" in data
        assert "divisions" in data
        assert "division_counts" in data
        
        assert isinstance(data["total_teams"], int)
        assert data["total_teams"] > 0
        assert isinstance(data["total_goals"], int)
        assert isinstance(data["division_counts"], dict)
        
        print(f"Stats OK: {data['total_teams']} teams, {data['total_goals']} goals, {data['divisions']} divisions")
        print(f"Division counts: {data['division_counts']}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
