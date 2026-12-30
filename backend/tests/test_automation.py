"""
Tests what the site does by itself. The clock stands still at 05:30 Swedish time on 10 April in the new season, and
Wikipedia is a handful of made-up pages.
"""
import asyncio
import copy
from datetime import datetime, timedelta, timezone

import httpx
import pytest

import automation
import content
import database
import recognize
import register
import server
from conftest import FEED, NEW_SEASON
from test_import_season import standings, table

UTC = timezone.utc


# --- Schedules ---

@pytest.mark.parametrize("schedule, after, expected", [
    ({"every": 30}, (2027, 4, 10, 3, 30), (2027, 4, 10, 4, 0)),
    ({"at": "05:30"}, (2027, 4, 10, 3, 29), (2027, 4, 10, 3, 30)),  # 05:30 is 03:30 UTC in the summer
    ({"at": "05:30"}, (2027, 4, 10, 3, 30), (2027, 4, 11, 3, 30)),
    ({"at": "05:30"}, (2027, 10, 30, 12, 0), (2027, 10, 31, 4, 30)),  # and 04:30 from the night when the clocks change
    ({"at": "00:15"}, (2027, 4, 10, 22, 30), (2027, 4, 11, 22, 15)),  # It is already the 11th in Sweden
    ({"at": "07:00", "weekday": 0}, (2027, 4, 10, 3, 30), (2027, 4, 12, 5, 0)),  # From a Saturday to the Monday
    ({"at": "05:30", "weekday": 5}, (2027, 4, 10, 3, 30), (2027, 4, 17, 3, 30)),  # A whole week
])
def test_next_time(schedule, after, expected):
    assert automation.next_time(schedule, datetime(*after, tzinfo=UTC)) == datetime(*expected, tzinfo=UTC)


# --- The engine ---

class TestEngine:

    @pytest.fixture
    def jobs(self, monkeypatch):
        """Two small jobs. "answer" decides how it goes for the first one, and "seconds" how long it takes."""
        class Jobs:
            answer = automation.Result("Klart")
            seconds = 0
            calls = 0

        async def first(db, state):
            Jobs.calls += 1
            await asyncio.sleep(Jobs.seconds)
            if isinstance(Jobs.answer, Exception):
                raise Jobs.answer
            return Jobs.answer

        async def second(db, state):
            return automation.Result("Klart")

        jobs = [automation.Job("first", "Första", "", first, {"at": "05:30"}),
                automation.Job("second", "Andra", "", second, {"every": 30})]
        monkeypatch.setattr(automation, "JOBS", {job.key: job for job in jobs})
        return Jobs

    def change(self, call, db, key, **fields):
        call(db["automations"].update_one, {"_id": key}, {"$set": fields}, True)

    def test_only_with_the_secret(self, api_client, monkeypatch, jobs):
        for headers in ({}, {"Authorization": "test-secret"}, {"Authorization": "Bearer wrong"}):
            assert api_client.get("/api/cron/tick", headers=headers).status_code == 401
        monkeypatch.setattr(automation, "CRON_SECRET", None)
        assert api_client.get("/api/cron/tick", headers={"Authorization": "Bearer None"}).status_code == 503
        assert jobs.calls == 0

    def test_without_a_database(self, api_client, jobs):
        """Not an error. Otherwise the log would be full of them until the database is there."""
        server.app.dependency_overrides[database.find_db] = lambda: None
        response = api_client.get("/api/cron/tick", headers={"Authorization": "Bearer test-secret"})
        assert response.status_code == 200 and response.json()["runs"] == []

    def test_every_job_runs_when_its_time_has_come(self, tick, jobs):
        """The first time everything is run"""
        assert tick() == {"first": "ok", "second": "ok"}
        assert tick(minutes=10) == {}
        assert tick(minutes=19) == {"second": "ok"}  # A minute early is close enough
        assert tick(hours=22) == {"second": "ok"}
        assert tick(hours=1, minutes=29) == {"first": "ok", "second": "ok"}

    def test_what_is_set_in_the_panel(self, tick, jobs, call, db):
        self.change(call, db, "first", on=False)
        assert tick() == {"second": "ok"}
        self.change(call, db, "first", on=True, schedule={"every": 60})
        assert tick(minutes=5) == {"first": "ok"}
        assert tick(minutes=60) == {"first": "ok", "second": "ok"}

    def test_the_emergency_stop(self, tick, jobs, call, db):
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"paused": True}}, True)
        assert tick() == {}
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"paused": False}})
        assert tick() == {"first": "ok", "second": "ok"}

    def test_never_two_at_the_same_time(self, clock, run, jobs, call, db):
        """A job that has been running for ten minutes will never be ready, so then it can start again"""
        self.change(call, db, "first", running_until=database.now_utc() + automation.LOCK)
        assert run("first") is None
        clock.shift(automation.LOCK)
        assert run("first")["status"] == "ok"

    def test_a_failure(self, tick, jobs, call, db):
        """It tries again every hour, three times. After that it waits for the ordinary time."""
        jobs.answer = automation.JobError("Det gick inte")
        assert tick()["first"] == "failed"
        started = database.now_utc()
        assert "first" not in tick(minutes=50)
        assert [tick(hours=1)["first"] for _ in range(3)] == ["failed"] * 3
        assert "first" not in tick(hours=2)

        state = call(automation.get_state, db, automation.JOBS["first"])
        assert (state["failures"], state["last_run"]["summary"]) == (4, "Det gick inte")
        assert state["failing_since"] == started

        jobs.answer = automation.Result("Klart")
        assert tick(hours=20)["first"] == "ok"
        state = call(automation.get_state, db, automation.JOBS["first"])
        assert (state["failures"], state["failing_since"]) == (0, None)

    def test_a_bug_does_not_stop_the_others(self, tick, jobs, call, db):
        jobs.answer = ZeroDivisionError("division by zero")
        assert tick() == {"first": "failed", "second": "ok"}
        runs = call(db["runs"].find({"job": "first"}).to_list)
        assert [run["summary"] for run in runs] == ["Oväntat fel: ZeroDivisionError('division by zero')"]

    def test_a_job_that_takes_too_long(self, tick, jobs, call, db, monkeypatch):
        """It is stopped before the server is, so that somebody gets to know"""
        monkeypatch.setattr(automation, "MAX_SECONDS", 0.05)
        jobs.seconds = 60
        assert tick() == {"first": "failed", "second": "ok"}
        assert call(db["runs"].find_one, {"job": "first"})["summary"] == "Det tog för lång tid, så jobbet avbröts."


# --- The tables ---

TEAMS = {
    "Allsvenskan": ["AIK", "Malmö FF", "Gais", "IFK Göteborg"],
    "Superettan": ["Örebro SK", "GIF Sundsvall"],
    "Division 1": ["Umeå FC", "Nordic United FC"],
    "Division 2": ["Bodens BK", "IFK Luleå"],
}


class Wikipedia:
    """The pages of the new season. Every team starts with one draw, 1-1."""

    def __init__(self, pages):
        self.pages = pages
        self.deducted = {}
        self.rows = {division: {team: [1, 0, 1, 0, 1, 1] for team in teams} for division, teams in TEAMS.items()}
        self.scorers = {"Allsvenskan": [("Anna Ek", "AIK", 1)], "Superettan": [("Bo Al", "Örebro SK", 1)]}
        for division in TEAMS:
            self.write(division)

    def play(self, home, away, goals, conceded):
        """The home team wins"""
        for division, rows in self.rows.items():
            for team, won, scored, let_in in ((home, 1, goals, conceded), (away, 0, conceded, goals)):
                if team in rows:
                    played, wins, draws, losses, f, a = rows[team]
                    rows[team] = [played + 1, wins + won, draws, losses + 1 - won, f + scored, a + let_in]
            self.write(division)

    def write(self, division):
        headings = {"Division 1": "<h2>Norra</h2>", "Division 2": "<h2>Serier</h2><h3>Norrland</h3>"}
        rows = [(team, *numbers, 3 * numbers[1] + numbers[2] - self.deducted.get(team, 0))
                for team, numbers in self.rows[division].items()]
        page = headings.get(division, "") + standings(*rows)
        if division in self.scorers:
            players = [[str(n), name, f'<a title="{team}">{team}</a>', str(goals)]
                       for n, (name, team, goals) in enumerate(self.scorers[division], 1)]
            page += table(["Rank", "Spelare", "Lag", "Mål"], players)
        self.pages[division, NEW_SEASON] = page

    def change_names(self, names):
        for division, rows in self.rows.items():
            self.rows[division] = {names.get(team, team): numbers for team, numbers in rows.items()}
            if division in self.scorers:
                self.scorers[division] = [(name, names.get(team, team), goals)
                                          for name, team, goals in self.scorers[division]]
            self.write(division)


class TestTables:

    @pytest.fixture
    def wikipedia(self, network, clock, monkeypatch):
        """The site does not have the new season yet"""
        results = {year: season for year, season in content.files.results.items() if year < NEW_SEASON}
        files = content.Content(copy.deepcopy(results))
        monkeypatch.setattr(content, "files", files)
        monkeypatch.setattr(content, "current", files)
        return Wikipedia(network.wikipedia)

    def points(self, api_client, season=NEW_SEASON):
        """What visitors see"""
        content._checked_at = 0.0
        entries = api_client.get(f"/api/marathon-table?season={season}").json()["entries"]
        return {team["team_name"]: team["weighted_points"] for team in entries}

    def approvals(self, call, db, **query):
        return call(db["approvals"].find(query).to_list)

    def test_a_new_season(self, api_client, wikipedia, run):
        """It is put on the site by itself, and the teams that we know get their county"""
        assert run("tabeller")["summary"] == f"Säsongen {NEW_SEASON} är upplagd med 10 lag och 5 matcher."
        assert self.points(api_client)["AIK"] == 3.0
        assert api_client.get("/api/seasons").json()["default_season"] == NEW_SEASON
        counties = {team["team_name"]: team["county"] for team in content.current.results[NEW_SEASON]["teams"]}
        assert (counties["AIK"], counties["Bodens BK"]) == ("Stockholm", "Norrbotten")
        assert [player["player_name"] for player in content.get_entries("players", NEW_SEASON)] == ["Anna Ek", "Bo Al"]

    def test_before_the_season(self, api_client, wikipedia, network, run):
        """In the winter there are no pages, or pages without tables"""
        network.wikipedia.clear()
        text = f"Säsongen {NEW_SEASON} finns inte på Wikipedia än. Tabellen för {NEW_SEASON - 1} visas."
        assert (run("tabeller")["status"], run("tabeller")["summary"]) == ("ok", text)
        network.wikipedia["Allsvenskan", NEW_SEASON] = "<h1>Allsvenskan</h1><p>Serien börjar i april.</p>"
        assert (run("tabeller")["status"], run("tabeller")["summary"]) == ("ok", text)
        assert NEW_SEASON not in content.current.results

    def test_a_season_without_a_source(self, wikipedia, going_on, no_source, network, run, clock):
        """Nothing is read from Wikipedia for the seasons after 2026, whatever it has. They begin at midnight in Sweden."""
        clock.move_to(datetime(2026, 12, 31, 22, 59, tzinfo=UTC))
        run("tabeller")
        assert network.wikipedia_calls == len(TEAMS)
        for year, moment in (2027, (2026, 12, 31, 23, 0)), (2027, (2027, 4, 10, 3, 30)), (2028, (2028, 4, 10, 3, 30)):
            clock.move_to(datetime(*moment, tzinfo=UTC))
            answer = run("tabeller")
            text = f"Ingen källa är kopplad för säsongen {year}. Tabellen för 2026 visas."
            assert (answer["status"], answer["summary"]) == ("ok", text)
        assert network.wikipedia_calls == len(TEAMS)
        assert len(network.asked_articles) == 1  # Once about IF Sylvia, see test_clubs.py
        assert max(content.current.results) == 2026

    def test_a_season_that_comes_in_parts(self, api_client, wikipedia, network, run):
        """Division 2 starts later than Allsvenskan"""
        division_2 = network.wikipedia.pop(("Division 2", NEW_SEASON))
        assert run("tabeller")["summary"] == f"Säsongen {NEW_SEASON} är upplagd med 8 lag och 4 matcher."
        network.wikipedia["Division 2", NEW_SEASON] = "<p>Snart så</p>"
        assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."
        network.wikipedia["Division 2", NEW_SEASON] = division_2
        assert run("tabeller")["summary"] == "Division 2 är upplagd."
        assert len(self.points(api_client)) == 10

    def test_a_copy_of_last_year(self, wikipedia, run, call, db):
        """Somebody may begin the page of the new season with a copy of the old one"""
        for _ in range(3):
            wikipedia.play("AIK", "Gais", 1, 0)
        assert run("tabeller")["status"] == "waiting"
        assert NEW_SEASON not in content.current.results
        assert self.approvals(call, db)[0]["reasons"] == [
            "Allsvenskan är ny, men där finns lag som redan har spelat 4 matcher"
        ]

    def test_a_round_of_matches(self, api_client, wikipedia, run):
        run("tabeller")
        wikipedia.play("AIK", "Malmö FF", 3, 1)
        wikipedia.play("Örebro SK", "GIF Sundsvall", 2, 0)
        assert run("tabeller")["summary"] == "4 lag har spelat. 2 matcher och 6 mål är nya."
        assert (self.points(api_client)["AIK"], self.points(api_client)["Örebro SK"]) == (12.0, 10.0)
        assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."

    def test_the_old_version_is_kept(self, wikipedia, run, call, db, clock, monkeypatch):
        """So that a change can be undone, but not for ever"""
        monkeypatch.setattr(automation, "KEEP_VERSIONS", 2)
        run("tabeller")
        for goals in (3, 4, 5):
            clock.shift(timedelta(days=1))
            wikipedia.play("AIK", "Gais", goals, 0)
            run("tabeller")
        versions = call(db["season_versions"].find({}).sort("replaced_at", 1).to_list)
        assert sorted(v["results"]["teams"][0]["goals_for"] for v in versions) == [4, 8]

    def test_a_division_with_errors(self, api_client, wikipedia, network, run):
        """It keeps the old numbers, and the others are updated"""
        run("tabeller")
        wikipedia.play("AIK", "Malmö FF", 3, 1)
        wikipedia.play("Örebro SK", "GIF Sundsvall", 2, 0)
        page = network.wikipedia["Superettan", NEW_SEASON]
        network.wikipedia["Superettan", NEW_SEASON] = page.replace("<td >3</td><td >1</td><td >+2</td>",
                                                                   "<td >4</td><td >1</td><td >+3</td>")
        result = run("tabeller")
        assert result["status"] == "failed"
        assert "Superettan: Målen, vinsterna eller de oavgjorda matcherna" in result["summary"]
        assert "2 lag har spelat." in result["summary"]
        assert (self.points(api_client)["AIK"], self.points(api_client)["Örebro SK"]) == (12.0, 2.5)

        del network.wikipedia["Superettan", NEW_SEASON]
        assert "Superettan: Sidan finns inte längre." in run("tabeller")["summary"]
        assert self.points(api_client)["Örebro SK"] == 2.5

        network.wikipedia["Superettan", NEW_SEASON] = page
        assert run("tabeller")["status"] == "ok"
        assert self.points(api_client)["Örebro SK"] == 10.0

    def test_a_page_that_somebody_has_broken(self, api_client, wikipedia, network, run):
        """The other divisions are updated as usual"""
        run("tabeller")
        wikipedia.play("AIK", "Malmö FF", 3, 1)
        network.wikipedia["Superettan", NEW_SEASON] = network.wikipedia["Superettan", NEW_SEASON].replace("<td >1</td>", "<td >1*</td>")
        result = run("tabeller")
        assert (result["status"], "Superettan: Det står ”1*” där det ska stå ett tal." in result["summary"]) == ("failed", True)
        assert self.points(api_client)["AIK"] == 12.0

    @pytest.mark.parametrize("status_code, problem", [
        (503, "Wikipedia svarar inte."), (429, "Wikipedia har för mycket att göra just nu."),
    ])
    def test_wikipedia_is_down(self, api_client, wikipedia, network, run, status_code, problem):
        run("tabeller")
        network.wikipedia["Superettan", NEW_SEASON] = httpx.Response(status_code)
        result = run("tabeller")
        assert (result["status"], result["summary"]) == ("failed", f"{problem} De gamla tabellerna ligger kvar.")
        assert len(self.points(api_client)) == 10

    @pytest.mark.parametrize("reason", [
        "Borta ur tabellen: Gais, IFK Göteborg",
        "Nya i tabellen: Örgryte IS, Kalmar FF",
        "AIK har spelat 0 matcher, förut 5",
        "Poängavdraget för AIK är 3, förut 0",
        "Skytteligan för Allsvenskan är tom",
        "Anna Ek har fler mål än hela AIK",
    ])
    def test_something_looks_strange(self, api_client, wikipedia, run, call, db, reason):
        """Then nothing is shown until somebody has said yes"""
        rows, scorers = wikipedia.rows["Allsvenskan"], wikipedia.scorers["Allsvenskan"]
        run("tabeller")
        for _ in range(4):
            wikipedia.play("AIK", "Malmö FF", 1, 0)
            run("tabeller")
        if reason.startswith("Borta"):
            del rows["Gais"], rows["IFK Göteborg"]
        elif reason.startswith("Nya"):
            rows["Örgryte IS"] = rows["Kalmar FF"] = [1, 0, 1, 0, 1, 1]
        elif reason.startswith("AIK"):
            rows["AIK"] = rows["Malmö FF"] = [0] * 6
        elif reason.startswith("Poängavdraget"):
            wikipedia.deducted = {"AIK": 3}
        elif reason.startswith("Skytteligan"):
            scorers.clear()
        else:
            scorers[0] = ("Anna Ek", "AIK", 6)
        wikipedia.write("Allsvenskan")
        before = self.points(api_client)

        assert run("tabeller")["status"] == "waiting"
        assert self.points(api_client) == before
        assert reason in self.approvals(call, db)[0]["reasons"]

    def test_only_the_latest_question_is_kept(self, api_client, wikipedia, run, call, db):
        run("tabeller")
        gone = wikipedia.rows["Allsvenskan"].pop("Gais"), wikipedia.rows["Allsvenskan"].pop("AIK")
        wikipedia.scorers["Allsvenskan"] = [("Cia Ask", "Malmö FF", 1)]
        wikipedia.write("Allsvenskan")
        run("tabeller")
        wikipedia.play("Malmö FF", "IFK Göteborg", 2, 0)
        run("tabeller")
        waiting, = self.approvals(call, db)
        assert {t["team_name"]: t["wins"] for t in waiting["results"]["teams"]}["Malmö FF"] == 1

        wikipedia.rows["Allsvenskan"] |= {"Gais": gone[0], "AIK": gone[1]}
        wikipedia.scorers["Allsvenskan"] = [("Anna Ek", "AIK", 1)]
        wikipedia.write("Allsvenskan")
        assert run("tabeller")["status"] == "ok"  # They are back, so there is nothing to ask about any more
        assert self.approvals(call, db) == []
        assert self.points(api_client)["Malmö FF"] == 12.0

    def test_always_ask(self, api_client, wikipedia, run, call, db):
        """Can be chosen in the panel"""
        run("tabeller")
        call(db["automations"].update_one, {"_id": "tabeller"}, {"$set": {"ask": True}})
        assert run("tabeller")["status"] == "ok"
        wikipedia.play("AIK", "Gais", 2, 0)
        assert run("tabeller")["status"] == "waiting"
        assert self.points(api_client)["AIK"] == 3.0
        assert self.approvals(call, db)[0]["reasons"] == ["2 lag har spelat. 1 match och 2 mål är nya."]

    def test_a_team_that_joins_in_the_beginning(self, api_client, wikipedia, run):
        """The groups in the lower divisions are put on the page one by one, so that is no reason to ask"""
        run("tabeller")
        wikipedia.rows["Division 2"] |= {"Rynninge IK": [0] * 6, "Karlslunds IF": [0] * 6}
        wikipedia.write("Division 2")
        assert run("tabeller")["status"] == "ok"
        assert len(self.points(api_client)) == 12

    def test_yes(self, api_client, wikipedia, run, call, db):
        """An approved change is shown, and is not asked about again"""
        run("tabeller")
        wikipedia.deducted = {"AIK": 1}
        wikipedia.write("Allsvenskan")
        run("tabeller")
        question, = self.approvals(call, db)
        assert call(automation.decide, db, question["_id"], True, "Anna")
        assert self.points(api_client)["AIK"] == 0.0
        assert call(automation.decide, db, question["_id"], False, "Bo") is None  # Too late
        assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."

        wikipedia.play("AIK", "Gais", 1, 0)
        assert run("tabeller")["status"] == "ok"  # The deduction is nothing new any more
        assert self.points(api_client)["AIK"] == 9.0

    def test_no(self, api_client, wikipedia, run, call, db):
        """The same numbers are not asked about again. Others are."""
        run("tabeller")
        wikipedia.deducted = {"AIK": 1}
        wikipedia.write("Allsvenskan")
        run("tabeller")
        assert call(automation.decide, db, self.approvals(call, db)[0]["_id"], False, "Anna")
        assert run("tabeller")["summary"] == "Wikipedia har samma siffror som du sa nej till. De visas inte."
        assert self.points(api_client)["AIK"] == 3.0
        assert self.approvals(call, db, status="waiting") == []

        wikipedia.play("AIK", "Gais", 1, 0)
        assert run("tabeller")["status"] == "waiting"

    def test_a_correction_while_a_question_waits(self, api_client, wikipedia, run, call, db):
        """It is still there after the answer"""
        run("tabeller")
        wikipedia.deducted = {"AIK": 1}
        wikipedia.write("Allsvenskan")
        run("tabeller")
        call(automation.same_team, db, "AIK", "AIK Fotboll", "Anna")
        call(automation.decide, db, self.approvals(call, db)[0]["_id"], True, "Anna")
        points = self.points(api_client)
        assert (points["AIK Fotboll"], "AIK" in points) == (0.0, False)

    def test_undo(self, api_client, wikipedia, run, call, db, clock):
        """The old version is shown until there is something new"""
        run("tabeller")
        clock.shift(timedelta(days=1))
        wikipedia.play("AIK", "Gais", 1, 0)
        run("tabeller")
        version, = call(db["season_versions"].find({}).to_list)
        assert call(automation.undo, db, version["_id"], "Anna")
        assert self.points(api_client)["AIK"] == 3.0
        assert run("tabeller")["summary"] == "Wikipedia har samma siffror som du sa nej till. De visas inte."
        assert self.points(api_client)["AIK"] == 3.0

        wikipedia.play("AIK", "Gais", 1, 0)
        assert run("tabeller")["status"] == "ok"
        assert self.points(api_client)["AIK"] == 21.0

    def test_what_somebody_has_chosen_in_the_panel(self, api_client, wikipedia, run, call, db):
        """A team keeps its name and county the next time, whatever Wikipedia says"""
        run("tabeller")
        chosen = {"name": "ÖSK", "county": "Närke"}
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"facts.orebro-sk": chosen}})
        wikipedia.play("Örebro SK", "GIF Sundsvall", 1, 0)
        assert run("tabeller")["status"] == "ok"
        team, = [t for t in content.get_entries("teams", NEW_SEASON) if t["team_id"] == "orebro-sk"]
        assert (team["team_name"], team["county"], team["weighted_points"]) == ("ÖSK", "Närke", 10.0)
        assert "ÖSK" in {player["team_name"] for player in content.get_entries("players", NEW_SEASON)}

    def test_a_team_that_is_written_in_another_way(self, api_client, wikipedia, run, call, db):
        """It is the same team the next time too"""
        run("tabeller")
        call(automation.same_team, db, "Örebro SK", "ÖSK Fotboll", "Anna")
        assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."
        wikipedia.play("Örebro SK", "GIF Sundsvall", 1, 0)
        assert run("tabeller")["status"] == "ok"
        points = self.points(api_client)
        assert (points["ÖSK Fotboll"], "Örebro SK" in points) == (10.0, False)
        assert "ÖSK Fotboll" in {player["team_name"] for player in content.get_entries("players", NEW_SEASON)}

    def test_a_team_that_is_written_in_two_ways(self, api_client, wikipedia, run, call, db):
        """When its name is corrected, both of them lead to the new name"""
        run("tabeller")
        call(automation.same_team, db, "ÖSK", "Örebro SK", "Anna")  # As in the top scorers, perhaps
        call(automation.same_team, db, "Örebro SK", "ÖSK Fotboll", "Anna")
        names = {each["spelling"]: each["name"] for each in content.current.settings["spellings"]}
        assert names == {"ÖSK": "ÖSK Fotboll", "Örebro SK": "ÖSK Fotboll"}
        assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."
        assert "Örebro SK" not in self.points(api_client)

    @pytest.mark.parametrize("matches, names, is_known", [
        (3, {"Örebro SK": "ÖSK Fotboll"}, True),
        (2, {"Örebro SK": "ÖSK Fotboll"}, False),  # That can be a coincidence
        (3, {"AIK": "AIK Fotboll", "Malmö FF": "MFF"}, False),  # Which is which?
        (3, {"Örebro SK": "Varbergs BoIS"}, False),  # Another club
    ])
    def test_the_source_changes_a_name(self, api_client, wikipedia, run, call, db, matches, names, is_known):
        """The team has the same numbers in the same series as the one that is gone, and nobody else has"""
        for _ in range(matches):
            for home, away in ("AIK", "Gais"), ("Malmö FF", "IFK Göteborg"), ("Örebro SK", "GIF Sundsvall"):
                wikipedia.play(home, away, 1, 0)
            run("tabeller")
        before = self.points(api_client)
        wikipedia.change_names(names)
        answer = run("tabeller")
        assert self.points(api_client) == before
        saved = content.current.settings.get("spellings", [])
        if not is_known:
            assert (answer["status"], saved) == ("waiting", [])
            assert f"Borta ur tabellen: {', '.join(names)}" in self.approvals(call, db)[0]["reasons"]
            return
        assert answer["summary"] == "Inget nytt sedan förra gången."
        assert saved == [{"spelling": "ÖSK Fotboll", "name": "Örebro SK", "by_numbers": True}]
        assert call(db["changes"].find_one, {"text": "ÖSK Fotboll räknas som Örebro SK, som hade samma siffror"})
        wikipedia.play("ÖSK Fotboll", "GIF Sundsvall", 1, 0)
        assert run("tabeller")["status"] == "ok"
        assert self.points(api_client)["Örebro SK"] > before["Örebro SK"]

    def test_a_new_name_that_we_know_already(self, api_client, wikipedia, run, call, db):
        """The source begins to use it one day, when the team has played too. Then there is nothing to ask about."""
        link = register.new_name("orebro-sk", "Örebro SK", "Örebro", "osk-fotboll", "ÖSK Fotboll", "ÖSK", NEW_SEASON)
        call(recognize.save, db, f"links.orebro-sk-{NEW_SEASON}", link)
        for name in "Örebro SK", "ÖSK Fotboll", "Örebro SK":
            wikipedia.change_names({"Örebro SK": name, "ÖSK Fotboll": name})
            if content.current.results.get(NEW_SEASON):
                assert run("tabeller")["summary"] == "Inget nytt sedan förra gången."
            for _ in range(4):
                wikipedia.play(name, "GIF Sundsvall", 1, 0)
                assert run("tabeller")["status"] == "ok"
        points = self.points(api_client)
        assert ("ÖSK Fotboll" in points, "Örebro SK" in points, len(points)) == (True, False, 10)
        assert "ÖSK Fotboll" in {player["team_name"] for player in content.get_entries("players", NEW_SEASON)}
        assert "spellings" not in content.current.settings
        page = api_client.get("/api/teams/orebro-sk").json()
        assert [(year["season"], year.get("name")) for year in page["history"]] == [
            (2027, None), (2026, "Örebro SK"), (2025, "Örebro SK")]

    def test_the_followers_of_a_team_with_a_new_name(self, wikipedia, run, call, db):
        """They follow the same team as before"""
        run("tabeller")
        call(db["users"].insert_one, {"_id": "anna@example.com", "followed_teams": ["gais", "orebro-sk"]})
        call(db["push_tokens"].insert_one, {"_id": "phone", "team_ids": ["orebro-sk", "osk-fotboll"]})
        call(automation.same_team, db, "Örebro SK", "ÖSK Fotboll", "Anna")
        assert call(db["users"].find_one, {})["followed_teams"] == ["gais", "osk-fotboll"]
        assert call(db["push_tokens"].find_one, {})["team_ids"] == ["osk-fotboll"]


# --- News ---

class TestNews:

    def read(self, api_client):
        content._checked_at = 0.0
        return api_client.get("/api/news").json()

    def test_visitors_get_what_is_collected(self, api_client, network, run, clock):
        clock.move_to(datetime(2026, 12, 27, 13, 0, tzinfo=UTC))
        assert run("nyheter")["summary"] == "3 nya artiklar."
        assert run("nyheter")["summary"] == "Inga nya artiklar."
        calls = network.feed_calls
        data = self.read(api_client)
        assert [item["source"] for item in data["items"]] == ["Bollsvenskan", "SVT Fotboll", "Fotbolldirekt"]
        assert data["items"][2] == {
            "id": "https://example.com/?p=10", "title": "FD: “Vi är bäst i allsvenskan”", "link": "https://example.com/FD",
            "source": "Fotbolldirekt", "summary": "Mål & assist […]", "published": "2026-12-27T09:00:00+00:00",
            "teams": [],
        }
        assert [source["name"] for source in data["sources"]] == ["Fotbolldirekt", "Bollsvenskan", "SVT Fotboll"]
        assert data["cached_at"] == "2026-12-27T13:00:00+00:00"
        assert network.feed_calls == calls

    def test_old_articles_stay(self, api_client, network, run):
        """Also when the source has replaced them with new ones"""
        run("nyheter")
        network.feeds["www.svt.se"] = FEED.format(name="SVT2", hour=13, description="")
        assert run("nyheter")["summary"] == "1 ny artikel."
        assert len(self.read(api_client)["items"]) == 4

    def test_what_is_hidden_in_the_panel(self, api_client, run, call, db):
        run("nyheter")
        call(db["news"].update_one, {"source": "SVT Fotboll"}, {"$set": {"hidden": True}})
        run("nyheter")
        assert [item["source"] for item in self.read(api_client)["items"]] == ["Bollsvenskan", "Fotbolldirekt"]

        sources = [{**source, "on": source["name"] != "Bollsvenskan"} for source in server.news.SOURCES]
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"news_sources": sources}})
        data = self.read(api_client)
        assert [item["source"] for item in data["items"]] == ["Fotbolldirekt"]
        assert data["sources"] == [{"name": "Fotbolldirekt"}]

    def test_a_silent_source(self, network, run, call, db, clock):
        """We remember since when"""
        run("nyheter")
        clock.shift(timedelta(hours=1))
        since = database.now_utc()
        working, network.feeds["www.svt.se"] = network.feeds["www.svt.se"], httpx.ConnectError("down")
        assert (run("nyheter")["status"], run("nyheter")["details"]) == ("ok", ["SVT Fotboll svarar inte"])
        clock.shift(timedelta(days=2))
        run("nyheter")

        def silent():
            sources = call(automation.get_state, db, automation.JOBS["nyheter"])["sources"]
            return {source["name"]: source["silent_since"] for source in sources if source["silent_since"]}
        assert silent() == {"SVT Fotboll": since}
        network.feeds["www.svt.se"] = working
        run("nyheter")
        assert silent() == {}

    def test_news_once_a_day(self, api_client, network, tick, call, db, monkeypatch):
        """If that is what somebody has chosen, visitors get what was collected then"""
        monkeypatch.setattr(automation, "JOBS", {"nyheter": automation.JOBS["nyheter"]})
        call(db["automations"].update_one, {"_id": "nyheter"}, {"$set": {"schedule": {"at": "05:30"}}}, True)
        assert tick() == {"nyheter": "ok"}
        assert tick(hours=20) == {}
        calls = network.feed_calls
        assert len(self.read(api_client)["items"]) == 3
        assert network.feed_calls == calls

    def test_when_the_automation_has_stopped(self, api_client, network, run, clock, call, db):
        """Then the sites are asked when somebody visits the page, as without a database"""
        run("nyheter")
        clock.shift(timedelta(hours=3))
        calls = network.feed_calls
        assert len(self.read(api_client)["items"]) == 3
        assert network.feed_calls == calls + 3

        call(db["news"].update_one, {"source": "SVT Fotboll"}, {"$set": {"hidden": True}})
        assert [item["source"] for item in self.read(api_client)["items"]] == ["Bollsvenskan", "Fotbolldirekt"]

        network.feeds = dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        assert (run("nyheter")["status"], run("nyheter")["summary"]) == ("failed", "Ingen av nyhetskällorna svarar.")


# --- Cleaning ---

def test_clean_up(call, db, run, clock):
    now = database.now_utc()
    call(db["sessions"].insert_many, [{"_id": "old", "expires_at": now.timestamp() - 1},
                                      {"_id": "new", "expires_at": now.timestamp() + 1}])
    call(db["runs"].insert_many, [{"_id": days, "started_at": now - timedelta(days=days)} for days in (59, 61)])
    call(db["news"].insert_many, [{"_id": days, "published": now - timedelta(days=days)} for days in (59, 61)])
    call(db["changes"].insert_many, [{"_id": days, "at": now - timedelta(days=days)} for days in (364, 366)])
    call(db["approvals"].insert_many, [{"_id": 1, "decided_at": now - timedelta(days=366)}, {"_id": 2}])
    assert run("stadning")["summary"] == "5 gamla rader är borttagna."
    left = {name: [doc["_id"] for doc in call(db[name].find({}).to_list)] for name in ("sessions", "news", "approvals")}
    assert left == {"sessions": ["new"], "news": [59], "approvals": [2]}
    assert run("stadning")["summary"] == "Det fanns inget att ta bort."
