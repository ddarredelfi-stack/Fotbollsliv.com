"""
Backend API Tests for Fotbollsliv Push Notification Endpoints
Tests the new notification system for following teams
"""

import pytest

import server

CRON = {"X-Cron-Secret": "test-secret"}


class TestNotificationRegister:
    """Test POST /api/notifications/register endpoint"""
    
    def test_register_push_token_success(self, api_client):
        """Test registering a push token with team_ids returns success"""
        response = api_client.post(
            "/api/notifications/register",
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
            "/api/notifications/register",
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
            "/api/notifications/register",
            json={
                "push_token": "ExponentPushToken[TEST_TOKEN_003]",
                "team_ids": ["AIK"]
            }
        )
        
        # Then update the teams
        response = api_client.post(
            "/api/notifications/update-teams",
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
            "/api/notifications/update-teams",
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
            "/api/notifications/check-updates",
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
            "/api/notifications/check-updates",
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

    def check(self, api_client, device, team_ids):
        body = {"push_token": device, "team_ids": team_ids}
        return api_client.post("/api/notifications/check-updates", json=body).json()["updates"]

    def test_match_is_reported_once(self, api_client, play):
        """Followed teams are stored as team_id. The API used to look for names only and never found any."""
        assert self.check(api_client, "phone", ["aik"]) == []

        name = play("aik")["team_name"]
        updates = self.check(api_client, "phone", ["aik"])
        assert [u["title"] for u in updates] == [f"{name} har spelat!"]
        assert "1 ny(a) match(er)" in updates[0]["body"]

        assert self.check(api_client, "phone", ["aik"]) == []

    def test_every_device_gets_the_update(self, api_client, play):
        """The first one to check used to take the news from everybody else"""
        for device in ("phone", "browser"):
            self.check(api_client, device, ["aik"])
        play("aik")
        for device in ("phone", "browser"):
            assert len(self.check(api_client, device, ["aik"])) == 1

    def test_newly_followed_team_starts_from_now(self, api_client, play):
        """No news about matches that were played before you followed the team"""
        self.check(api_client, "phone", ["aik"])
        play("bk-hacken")
        assert self.check(api_client, "phone", ["aik", "bk-hacken"]) == []
        play("bk-hacken")
        assert len(self.check(api_client, "phone", ["aik", "bk-hacken"])) == 1


class TestNotificationSendPush:
    """Test POST /api/notifications/send-push endpoint"""
    
    def test_send_push_notifications(self, api_client):
        """Test triggering push notifications - returns sent count"""
        response = api_client.post("/api/notifications/send-push", headers=CRON)
        assert response.status_code == 200
        
        data = response.json()
        assert "sent" in data
        assert isinstance(data["sent"], int)
        print(f"Send push OK: {data['sent']} notifications sent, {data.get('total_registrations', 0)} registrations")

    def register(self, api_client, device, team_ids):
        api_client.post("/api/notifications/register", json={"push_token": device, "team_ids": team_ids})

    def send(self, api_client):
        return api_client.post("/api/notifications/send-push", headers=CRON).json()

    def test_requires_the_secret(self, api_client, monkeypatch):
        """Only the scheduled job may trigger a push"""
        url = "/api/notifications/send-push"
        assert api_client.post(url).status_code == 401
        assert api_client.post(url, headers={"X-Cron-Secret": "wrong"}).status_code == 401

        monkeypatch.setattr(server, "CRON_SECRET", None)
        assert api_client.post(url).status_code == 503
        assert api_client.post(url, headers={"X-Cron-Secret": ""}).status_code == 503

    def test_one_push_per_match(self, api_client, network, play):
        """The first run only remembers the table. After that every match gives one push."""
        self.register(api_client, "phone", ["aik"])
        self.register(api_client, "other phone", ["malmo-ff"])
        assert self.send(api_client) == {"sent": 0, "total_registrations": 2}

        name = play("aik")["team_name"]
        assert self.send(api_client)["sent"] == 1
        assert [(p["to"], p["title"]) for p in network.pushes] == [("phone", f"{name} har spelat!")]

        assert self.send(api_client)["sent"] == 0

    def test_team_followed_on_match_day(self, api_client, play):
        """The job remembers all teams, not only those that somebody already followed"""
        self.send(api_client)
        self.register(api_client, "phone", ["aik"])
        play("aik")
        assert self.send(api_client)["sent"] == 1

    def test_checking_in_the_app_does_not_stop_the_push(self, api_client, play):
        """The push job and the button in the app keep track separately"""
        body = {"push_token": "phone", "team_ids": ["aik"]}
        self.register(api_client, "phone", ["aik"])
        self.send(api_client)
        api_client.post("/api/notifications/check-updates", json=body)
        play("aik")
        assert len(api_client.post("/api/notifications/check-updates", json=body).json()["updates"]) == 1
        assert self.send(api_client)["sent"] == 1

    def test_a_device_cannot_disturb_the_push_job(self, api_client, play):
        """The token comes from outside, so "push" as a token must not hit the job's own snapshot"""
        self.register(api_client, "phone", ["aik"])
        self.send(api_client)
        api_client.post("/api/notifications/check-updates", json={"push_token": "push", "team_ids": ["malmo-ff"]})
        play("aik")
        assert self.send(api_client)["sent"] == 1

    def test_disabled_device_gets_nothing(self, api_client, network, play):
        """Test the switch in the app"""
        self.register(api_client, "phone", ["aik"])
        self.send(api_client)
        api_client.post("/api/notifications/update-teams", json={"push_token": "phone", "team_ids": ["aik"], "enabled": False})
        play("aik")
        assert self.send(api_client) == {"sent": 0, "total_registrations": 0}

    def test_tries_again_after_an_expo_failure(self, api_client, network, play):
        """A push must not be lost because Expo was down"""
        self.register(api_client, "phone", ["aik"])
        self.send(api_client)
        play("aik")
        network.expo_down = True
        assert api_client.post("/api/notifications/send-push", headers=CRON).status_code == 502
        network.expo_down = False
        assert self.send(api_client)["sent"] == 1

    def test_many_devices(self, api_client, network, play):
        """Expo accepts at most 100 messages per request, and phones without the app are forgotten"""
        for n in range(230):
            self.register(api_client, f"phone {n}", ["aik"])
        self.send(api_client)
        play("aik")
        network.uninstalled = {"phone 7"}
        assert self.send(api_client) == {"sent": 229, "total_registrations": 230}
        assert [len(batch) for batch in network.push_batches] == [100, 100, 30]
        assert self.send(api_client)["total_registrations"] == 229


class TestWithoutDatabase:
    """MongoDB is only needed for accounts and notifications"""

    def test_only_accounts_and_notifications_are_disabled(self, api_client):
        """The rest of the API works without MONGO_URL"""
        server.app.dependency_overrides.clear()
        account = {"email": "test@example.com", "password": "hemligt123", "name": "Test"}
        for path, body in (
            ("auth/register", account), ("auth/login", account), ("notifications/register", {"push_token": "phone"})
        ):
            response = api_client.post(f"/api/{path}", json=body)
            assert (response.status_code, response.json()["detail"]) == (503, "Konton och notiser är inte påslagna än")
        assert api_client.get("/api/marathon-table").status_code == 200
        assert api_client.get("/api/auth/me").status_code == 401  # Nobody can be logged in

    def test_database_failure(self, api_client):
        """A database that does not answer gives a readable error, and does not log anybody out"""
        def broken():
            raise server.PyMongoError("No servers found")

        server.app.dependency_overrides[server.get_db] = broken
        response = api_client.get("/api/auth/me", headers={"X-Session-Token": "a-valid-token"})
        assert response.status_code == 503
        assert response.json()["detail"] == "Databasen svarar inte just nu. Försök igen om en stund."


class TestStatsEndpoint:
    """Test GET /api/stats returns dynamic computed stats"""
    
    def test_stats_returns_dynamic_data(self, api_client):
        """Test /api/stats returns total_teams, total_goals, division_counts"""
        response = api_client.get("/api/stats?season=2025")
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
