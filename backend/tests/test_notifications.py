"""
Backend API Tests for Fotbollsliv Push Notification Endpoints
Tests the new notification system for following teams
"""

import asyncio

import pytest

import automation
import content
import database
import server
from conftest import NEW_SEASON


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
        assert updates[0]["body"].startswith(f"{name} har spelat en match och ")
        assert updates[0]["body"].endswith(" viktade poäng.")

        assert self.check(api_client, "phone", ["aik"]) == []

    def test_a_match_that_another_server_knows_about(self, api_client, call, db):
        """The results that this server has read may be old"""
        assert self.check(api_client, "phone", ["aik"]) == []
        results = automation.only_results(content.current.results[NEW_SEASON])
        teams = [team | {"wins": 1, "goals_for": 1} if team["team_name"] == "AIK" else team for team in results["teams"]]
        old = content.current
        call(automation.save_season, db, {**results, "teams": teams}, "Automatiken", "ett test")
        content.current, content._checked_at = old, 0.0
        assert [update["team_name"] for update in self.check(api_client, "phone", ["aik"])] == ["AIK"]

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


class TestPush:
    """Test the automation that sends push notifications"""

    def register(self, api_client, device, team_ids):
        api_client.post("/api/notifications/register", json={"push_token": device, "team_ids": team_ids})

    def test_one_push_per_match(self, api_client, network, play, run):
        """The first run only remembers the table. After that every match gives one push."""
        self.register(api_client, "phone", ["aik"])
        self.register(api_client, "other phone", ["malmo-ff"])
        assert run("notiser")["summary"] == "Inget lag har spelat sedan sist."

        name = play("aik")["team_name"]
        assert run("notiser")["summary"] == "1 lag har spelat. 1 notis till 1 telefon."
        assert [(p["to"], p["title"]) for p in network.pushes] == [("phone", f"{name} har spelat!")]

        run("notiser")
        assert len(network.pushes) == 1

    def test_team_followed_on_match_day(self, api_client, network, play, run):
        """The job remembers all teams, not only those that somebody already followed"""
        run("notiser")
        self.register(api_client, "phone", ["aik"])
        play("aik")
        run("notiser")
        assert len(network.pushes) == 1

    def test_checking_in_the_app_does_not_stop_the_push(self, api_client, network, play, run):
        """The push job and the button in the app keep track separately"""
        body = {"push_token": "phone", "team_ids": ["aik"]}
        self.register(api_client, "phone", ["aik"])
        run("notiser")
        api_client.post("/api/notifications/check-updates", json=body)
        play("aik")
        assert len(api_client.post("/api/notifications/check-updates", json=body).json()["updates"]) == 1
        run("notiser")
        assert len(network.pushes) == 1

    def test_a_device_cannot_disturb_the_push_job(self, api_client, network, play, run):
        """The token comes from outside, so "push" as a token must not hit the job's own snapshot"""
        self.register(api_client, "phone", ["aik"])
        run("notiser")
        api_client.post("/api/notifications/check-updates", json={"push_token": "push", "team_ids": ["malmo-ff"]})
        play("aik")
        run("notiser")
        assert len(network.pushes) == 1

    def test_disabled_device_gets_nothing(self, api_client, network, play, run):
        """Test the switch in the app"""
        self.register(api_client, "phone", ["aik"])
        run("notiser")
        api_client.post("/api/notifications/update-teams", json={"push_token": "phone", "team_ids": ["aik"], "enabled": False})
        play("aik")
        assert run("notiser")["summary"] == "1 lag har spelat, men ingen följer dem i appen."
        assert network.pushes == []

    def test_tries_again_after_an_expo_failure(self, api_client, network, play, run):
        """A push must not be lost because Expo was down"""
        self.register(api_client, "phone", ["aik"])
        run("notiser")
        play("aik")
        network.expo_down = True
        assert run("notiser")["status"] == "failed"
        network.expo_down = False
        assert run("notiser")["status"] == "ok"
        assert len(network.pushes) == 1

    def test_many_devices(self, api_client, network, play, run, call, db):
        """Expo accepts at most 100 messages per request, and phones without the app are forgotten"""
        for n in range(230):
            self.register(api_client, f"phone {n}", ["aik"])
        run("notiser")
        play("aik")
        network.uninstalled = {"phone 7"}
        assert run("notiser")["summary"] == "1 lag har spelat. 229 notiser till 230 telefoner."
        assert [len(batch) for batch in network.push_batches] == [100, 100, 30]
        assert call(db["push_tokens"].count_documents, {}) == 229

    def test_stopped_halfway(self, api_client, network, play, run, monkeypatch):
        """The ones who already got the notification do not get it again"""
        for n in range(150):
            self.register(api_client, f"phone {n}", ["aik"])
        run("notiser")
        play("aik")
        answer = network.handle_async_request

        async def slow_after_the_first(request):
            await asyncio.sleep(60 if network.push_batches else 0)
            return await answer(request)

        with monkeypatch.context() as patch:
            patch.setattr(network, "handle_async_request", slow_after_the_first)
            patch.setattr(automation, "MAX_SECONDS", 0.5)
            assert run("notiser")["summary"] == "Det tog för lång tid, så jobbet avbröts."
        assert run("notiser")["summary"] == "Inget lag har spelat sedan sist."
        assert len(network.pushes) == 100


class TestWithoutDatabase:
    """MongoDB is only needed for accounts and notifications"""

    def test_only_accounts_and_notifications_are_disabled(self, api_client):
        """The rest of the API works without MONGO_URL"""
        server.app.dependency_overrides[database.find_db] = lambda: None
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

        server.app.dependency_overrides[database.get_db] = broken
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
        assert "division_names" in data
        assert "division_counts" in data
        
        assert isinstance(data["total_teams"], int)
        assert data["total_teams"] > 0
        assert isinstance(data["total_goals"], int)
        assert isinstance(data["division_counts"], dict)
        
        print(f"Stats OK: {data['total_teams']} teams, {data['total_goals']} goals, {len(data['division_names'])} divisions")
        print(f"Division counts: {data['division_counts']}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
