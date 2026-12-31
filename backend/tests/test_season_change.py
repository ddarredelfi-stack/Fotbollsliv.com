"""
Tests how the site goes from one season to the next: the numbers on the shirts, the arrows, when the series begin and the
lock. The pages in the panel are tested in test_admin.py.
"""
from datetime import date, datetime, timezone

import pytest

import automation
import content
import season_change
import swedish
from conftest import NEW_SEASON, PLAYED_SEASON

ORDER = [team["team_id"] for team in content.files.seasons[PLAYED_SEASON]["teams"]]  # In the last season


def find(team_id: str, season: int = NEW_SEASON) -> dict:
    return next(team for team in content.get_entries("teams", season) if team["team_id"] == team_id)


def ranks(season: int = NEW_SEASON) -> dict:
    """The teams that have a number"""
    return {team["team_id"]: team["rank"] for team in content.get_entries("teams", season) if team["rank"]}


@pytest.fixture
def morning(call, db, clock):
    """What the automation publishes at 05:30 one day in the new season. "wins" is how many matches each team has won, and
    the rest of them have not played."""
    def publish(month, day, **wins):
        clock.move_to(datetime(NEW_SEASON, month, day, 3, 30, tzinfo=timezone.utc))
        call(content.refresh, db)
        if wins:
            season = automation.only_results(content.current.results[NEW_SEASON])
            ids = content.current.seasons[NEW_SEASON]["ids"]
            teams = [{**team, "wins": wins.get(ids[team["team_name"]].replace("-", "_"), 0)} for team in season["teams"]]
            call(automation.publish_season, db, {**season, "teams": teams}, "Automatiken", "Ett test.")
    return publish


@pytest.fixture
def log(call, db):
    return lambda: [change["text"] for change in call(db["changes"].find({}).sort("at", 1).to_list)]


# --- The numbers ---

def test_a_number_after_the_first_match(play):
    """The ones that wait are last, in the same order as a year ago"""
    assert ranks() == {} and [team["team_id"] for team in content.get_entries("teams", NEW_SEASON)] == ORDER
    play("fc-gute")
    play("aik")
    teams = content.get_entries("teams", NEW_SEASON)
    assert ranks() == {"aik": 1, "fc-gute": 2}  # The same points, but a match in Allsvenskan weighs more
    assert [team["team_id"] for team in teams[2:]] == [team_id for team_id in ORDER if team_id not in ranks()]
    assert {team["display_rank"] for team in teams[2:]} == {None}


def test_what_the_site_gets(play, api_client):
    """A team without a number is never counted, and nobody is told that it is last"""
    def get(path):
        content._checked_at = 0.0
        return api_client.get(f"/api/{path}").json()

    before = get("marathon-table")
    assert (before["season"], before["total"], before["waiting"], before["is_over"]) == (PLAYED_SEASON, len(ORDER), 0, True)
    assert before["start"] == {
        "season": NEW_SEASON, "days": "22–23 maj", "until": f"{NEW_SEASON}-05-23",
        "series": "Allsvenskan, Superettan, Ettan och division 2",
    }
    for team_id in ("aik", "gais", "gif-sundsvall"):
        play(team_id)
    table = get("marathon-table?per_page=5")
    assert (table["season"], table["total"], table["waiting"], table["is_over"]) == (NEW_SEASON, 3, len(ORDER) - 3, False)
    assert [team["rank"] for team in table["entries"]] == [1, 2, 3, None, None]
    assert table["start"]["series"] == "Ettan och division 2"  # The other two have begun
    assert [team["team_id"] for team in get("teams-list")["teams"]] == ["aik", "gais", "gif-sundsvall"]
    stats = get("stats")
    assert len(stats["waiting"]) == 5 and stats["climbers"] == [] and stats["best_win_pct_team"] is None

    page = get("teams/fc-gute")
    assert (page["season"], page["team"]["rank"], page["total"], page["waiting"]) == (NEW_SEASON, None, 3, len(ORDER) - 3)
    assert page["neighbours"] == [] and page["county"] == {"total": 1, "rank": None}
    assert page["start"] == {**before["start"], "series": "division 2 Norra Svealand"}
    assert [(year["season"], year["rank"]) for year in page["history"]][0] == (NEW_SEASON, None)
    assert get("compare-teams?team1=aik&team2=fc-gute")["season"] == PLAYED_SEASON  # Until both of them have played
    assert get("compare-teams?team1=aik&team2=gais")["season"] == NEW_SEASON


# --- The arrows ---

class TestArrows:

    def test_a_season_that_is_over(self):
        """The arrow shows the year"""
        before = ranks(PLAYED_SEASON - 1)
        for team in content.get_entries("teams", PLAYED_SEASON):
            assert (team["last_rank"], team["last_year"], team["since"]) == (*[before.get(team["team_id"])] * 2, "year")
            assert team["climbed"] == (before[team["team_id"]] - team["rank"] if team["team_id"] in before else None)
        assert sum(team["is_new"] for team in content.get_entries("teams", PLAYED_SEASON)) == 16
        first = content.get_entries("teams", PLAYED_SEASON - 1)  # There is nothing to compare it with
        assert not any(team["last_rank"] or team["climbed"] or team["is_new"] for team in first)

    def test_other_divisions_than_a_year_ago(self):
        """Among 16 teams everybody has a better place than among 148"""
        results = content.current.results
        results[NEW_SEASON]["teams"] = [
            {**team, "wins": 1} for team in results[NEW_SEASON]["teams"] if team["division"] == "Allsvenskan"]
        content.current.__post_init__()
        teams = content.get_entries("teams", NEW_SEASON)
        assert len(teams) == 16 and find("ik-sirius")["last_year"] == 1
        assert not any(team["climbed"] or team["is_new"] or team["last_rank"] for team in teams)

    @pytest.mark.parametrize("many, is_compared", [(1, True), (7, True), (8, False)])
    def test_a_few_teams_in_a_new_division(self, many, is_compared):
        """The others keep their arrows, and the climbers of the year are still there"""
        season = content.current.results[PLAYED_SEASON]
        climbers = [team["team_id"] for team in content.find_climbers(content.get_entries("teams", PLAYED_SEASON))]
        last = [team["team_name"] for team in content.get_entries("teams", PLAYED_SEASON)[-many:]]
        season["teams"] = [{**team, "division": "Division 3"} if team["team_name"] in last else team for team in season["teams"]]
        content.current.__post_init__()
        teams, before = content.get_entries("teams", PLAYED_SEASON), ranks(PLAYED_SEASON - 1)
        assert sum(team["division"] == "Division 3" for team in teams) == many
        arrows = {team["team_id"]: team["last_rank"] for team in teams if team["last_rank"]}
        assert arrows == ({name: rank for name, rank in before.items() if name in ranks(PLAYED_SEASON)} if is_compared else {})
        assert [team["team_id"] for team in content.find_climbers(teams)] == (climbers if is_compared else [])

    def test_the_last_week(self, morning):
        morning(5, 23, aik=2, gais=1)
        assert (ranks(), find("aik")["last_rank"], find("aik")["since"]) == ({"aik": 1, "gais": 2}, None, "week")
        morning(5, 29, aik=2, gais=3)
        assert (ranks(), find("gais")["last_rank"]) == ({"gais": 1, "aik": 2}, None)  # It has only been six days
        morning(5, 30)  # There is nothing new this morning, but now it was a week ago
        assert (find("gais")["last_rank"], find("aik")["last_rank"]) == (2, 1)
        morning(6, 5)
        assert (find("gais")["last_rank"], find("aik")["last_rank"]) == (1, 2)

    def test_many_have_just_got_their_number(self, morning):
        """Then the others fall without having done anything"""
        morning(5, 23, fc_gute=1)
        morning(5, 30, fc_gute=1, aik=1, gais=1)
        assert (find("fc-gute")["rank"], find("fc-gute")["last_rank"]) == (3, None)
        morning(6, 6)
        assert find("fc-gute")["last_rank"] == 3

    def test_a_year_when_only_some_have_begun(self, play):
        """Number 1 of 1 has not climbed 19 places since last year"""
        assert (play("fc-gute")["last_year"], find("fc-gute")["climbed"]) == (ORDER.index("fc-gute") + 1, None)
        for team_id in ORDER:
            if team_id != "aik":
                play(team_id)
        assert find("fc-gute")["climbed"] == find("fc-gute")["last_year"] - find("fc-gute")["rank"]  # One of 148 is missing
        assert find("aik")["climbed"] is None

    def test_numbers_that_were_wrong(self, morning, call, db):
        """The arrow must not start from there"""
        morning(5, 23, aik=2, gais=1)
        morning(5, 24, aik=2, gais=9)
        assert ranks() == {"gais": 1, "aik": 2}
        versions = call(db["season_versions"].find({"season": NEW_SEASON}).sort("replaced_at", -1).to_list)
        call(automation.undo, db, versions[0]["_id"], "Olga Ägare")
        assert ranks() == {"aik": 1, "gais": 2}
        morning(5, 31)
        assert (find("aik")["last_rank"], find("gais")["last_rank"]) == (1, 2)


# --- When the series begin ---

@pytest.mark.parametrize("day, words, until", [
    ("2027-04-03", "3–4 april", "2027-04-04"), ("2027-07-31", "31 juli–1 augusti", "2027-08-01"),  # Saturdays
    ("2027-04-04", "4 april", "2027-04-04"), ("2027-04-05", "5 april", "2027-04-05"),
])
def test_the_days_of_a_round(day, words, until):
    assert swedish.first_round(date.fromisoformat(day)) == (words, date.fromisoformat(until))


class TestDates:

    @pytest.fixture(autouse=True)
    def calendar(self, monkeypatch):
        """Nobody knows when Ettan Södra and most of division 2 begin"""
        april = {"first": f"{NEW_SEASON}-04-03", "source": "https://example.com/"}
        monkeypatch.setitem(season_change.CALENDAR, NEW_SEASON, {
            "Allsvenskan": {**april, "last": f"{NEW_SEASON}-11-28"}, "Superettan": april, "Ettan Norra": april,
            "Division 2 Norrland": {"first": f"{NEW_SEASON}-04-24", "matches": 25, "source": "https://example.com/"},
        })

    def start(self, days="3–4 april", until="04-04", series="Allsvenskan, Superettan och Ettan Norra"):
        return {"season": NEW_SEASON, "days": days, "until": until and f"{NEW_SEASON}-{until}", "series": series}

    def test_what_visitors_wait_for(self, play):
        assert season_change.next_start(PLAYED_SEASON) == self.start()
        assert season_change.next_start(PLAYED_SEASON - 1) is None  # The season after that one is over too
        teams = {team["team_id"]: content.series_name(team) for team in content.get_entries("teams", NEW_SEASON)}
        for team_id in (next(team_id for team_id, name in teams.items() if name == series)
                        for series in ("Allsvenskan", "Superettan", "Ettan Norra")):
            play(team_id)
        assert season_change.next_start(NEW_SEASON) == self.start("24–25 april", "04-25", "division 2 Norrland")
        assert season_change.without_date(NEW_SEASON) == (
            "Ettan Södra, division 2 Norra Götaland, division 2 Norra Svealand, division 2 Södra Götaland, "
            "division 2 Södra Svealand och division 2 Västra Götaland")
        play(next(team_id for team_id, name in teams.items() if name == "Division 2 Norrland"))
        assert season_change.next_start(NEW_SEASON) == self.start(None, None, None)
        for series in set(teams.values()):
            play(next(team_id for team_id, name in teams.items() if name == series))
        assert season_change.next_start(NEW_SEASON) is None

    def test_one_team(self):
        """Without the tables of the next season nobody knows which series it plays in then"""
        def start_of(team_id):
            return season_change.next_start_of(find(team_id, PLAYED_SEASON), PLAYED_SEASON)
        assert (start_of("aik"), start_of("fc-gute")) == (self.start(series="Allsvenskan"), self.start(None, None, None))
        assert season_change.next_start_of(find("ifk-ostersund"), NEW_SEASON)["days"] == "24–25 april"
        del content.current.results[NEW_SEASON]
        content.current.__post_init__()
        assert (start_of("aik"), start_of("fc-gute")) == (self.start(series=None), None)

    def test_somebody_knows_more_than_the_file(self, call, db, log):
        def save(**series):
            dates = {name: {key: season_change.dates_of(NEW_SEASON, name).get(key, "") for key in ("first", "last")}
                     for name in season_change.series_of(NEW_SEASON)}
            changed = {name.replace("_", " "): days for name, days in series.items()}
            return call(season_change.save_dates, db, NEW_SEASON, {name: days | changed.get(name, {})
                                                                  for name, days in dates.items()}, "Olga Ägare")
        assert not save() and "dates" not in content.current.settings
        assert save(Ettan_Södra={"first": f"{NEW_SEASON}-04-03"}, Superettan={"first": ""})
        assert season_change.next_start(PLAYED_SEASON)["series"] == "Allsvenskan och Ettan"
        assert season_change.dates_of(NEW_SEASON, "Allsvenskan")["last"] == f"{NEW_SEASON}-11-28"
        assert log() == [f"Datumen för säsongen {NEW_SEASON} är ändrade"]
        assert save(Ettan_Södra={"first": ""}, Superettan={"first": f"{NEW_SEASON}-04-03"})  # As in the file again
        assert content.current.settings["dates"] == {str(NEW_SEASON): {}}
        assert season_change.next_start(PLAYED_SEASON) == self.start()

    def test_the_number_of_matches(self):
        """Two against each of the others, if nobody has said something else"""
        progress = season_change.progress(NEW_SEASON)
        assert [each["matches"] for each in progress.values()] == [240, 240, 480, 5 * 182 + 14 * 25 // 2]


# --- Which season the site shows first ---

class TestChange:

    def test_it_changes_by_itself(self, morning, log):
        """When the first result has come, and not on a certain day"""
        morning(5, 30)
        assert content.default_season() == PLAYED_SEASON and season_change.is_late_to_begin(NEW_SEASON)
        morning(5, 31, aik=1)
        assert content.default_season() == NEW_SEASON and not season_change.is_late_to_begin(NEW_SEASON)
        changed = content.current.settings["changed_to"]
        assert (changed["season"], changed["by"]) == (NEW_SEASON, "Automatiken")
        assert changed["at"] == datetime(NEW_SEASON, 5, 31, 3, 30, tzinfo=timezone.utc)
        assert log()[-1] == f"Sajten visar säsongen {NEW_SEASON}"
        morning(6, 1, aik=2)
        assert content.current.settings["changed_to"] == changed  # It is still the same season

    def test_somebody_wants_to_wait(self, morning, call, db, log, api_client):
        call(season_change.stay_on, db, PLAYED_SEASON, "Olga Ägare")
        assert log() == [f"Sajten byter inte till {NEW_SEASON} av sig själv"]
        morning(5, 23, aik=1)
        assert (content.default_season(), season_change.held_back()) == (PLAYED_SEASON, NEW_SEASON)
        content._checked_at = 0.0
        assert api_client.get("/api/seasons").json()["seasons"] == [PLAYED_SEASON, PLAYED_SEASON - 1]
        assert api_client.get(f"/api/marathon-table?season={NEW_SEASON}").json()["season"] == PLAYED_SEASON
        assert api_client.get("/api/teams/aik").json()["season"] == PLAYED_SEASON

        call(season_change.follow, db, "Olga Ägare")
        assert (content.default_season(), season_change.held_back()) == (NEW_SEASON, None)
        assert content.current.settings["changed_to"]["by"] == "Olga Ägare"
        call(season_change.stay_on, db, PLAYED_SEASON, "Olga Ägare")
        assert content.default_season() == PLAYED_SEASON
        assert log()[-2:] == [f"Sajten visar säsongen {NEW_SEASON}", f"Sajten visar {PLAYED_SEASON} igen"]


# --- The lock ---

class TestLock:
    LAST_DAY = date(NEW_SEASON, 11, 27)

    @pytest.fixture
    def at(self, call, db, clock, monkeypatch):
        """The numbers of the new season are the ones from the year before, so every match has been played. "at" is a morning
        so many days after the last round."""
        norrland = season_change.CALENDAR[NEW_SEASON]["Division 2 Norrland"] | {"matches": 22}
        monkeypatch.setitem(season_change.CALENDAR[NEW_SEASON], "Division 2 Norrland", norrland)
        results = automation.only_results(content.current.results[PLAYED_SEASON]) | {"season": NEW_SEASON}

        def move(days):
            clock.move_to(datetime(NEW_SEASON, 11, 27, 4, 30, tzinfo=timezone.utc))
            clock.shift(days * 24 * 3600)
            call(season_change.end_seasons, db)
        clock.move_to(datetime(NEW_SEASON, 11, 27, 4, 30, tzinfo=timezone.utc))
        call(automation.publish_season, db, results, "Automatiken", "Ett test.")
        return move

    def test_two_weeks_after_the_last_match(self, at, call, db, log):
        at(days=0)
        assert not content.current.is_over(NEW_SEASON)  # There are matches this evening
        at(days=1)
        assert content.current.results[NEW_SEASON]["over_on"] == str(self.LAST_DAY)
        assert log()[-1] == f"Säsongen {NEW_SEASON} är slut. Alla matcher är spelade."
        assert find("aik")["since"] == "year" and find("aik")["climbed"] == 0
        assert season_change.lock_day(NEW_SEASON) == date(NEW_SEASON, 12, 11)
        at(days=13)
        assert not content.current.is_locked(NEW_SEASON)
        at(days=14)
        assert content.current.is_locked(NEW_SEASON) and season_change.lock_day(NEW_SEASON) is None
        assert content.current.results[NEW_SEASON]["weights"] == {
            "Allsvenskan": 3.0, "Superettan": 2.5, "Division 1": 2.0, "Division 2": 1.6}
        assert log()[-1] == f"Säsongen {NEW_SEASON} är låst med sina vikter"

    def test_new_weights_move_no_team(self, at, call, db):
        """In a season that is locked"""
        at(days=1)
        at(days=14)
        before = {season: ranks(season) for season in content.current.results}
        weights = {"multipliers": {"Allsvenskan": 1.7, "Division 2": 1.7}}
        call(season_change.save_setting, db, {"$set": weights, "$inc": {"content_version": 1}})
        assert content.current.multipliers_for(NEW_SEASON + 1)["Allsvenskan"] == 1.7
        assert {season: ranks(season) for season in content.current.results} == before
        assert len(before[PLAYED_SEASON - 1]) == len(before[PLAYED_SEASON]) == 148

    def test_a_match_is_missing(self, at, call, db):
        """Then somebody has to look at it"""
        results = automation.only_results(content.current.results[NEW_SEASON])
        teams = [{**team, "wins": team["wins"] - (team["team_name"] == "AIK")} for team in results["teams"]]
        call(automation.publish_season, db, {**results, "teams": teams}, "Automatiken", "Ett test.")
        at(days=6)
        assert not content.current.is_over(NEW_SEASON) and not season_change.is_late_to_end(NEW_SEASON)
        at(days=7)
        assert not content.current.is_over(NEW_SEASON) and season_change.is_late_to_end(NEW_SEASON)

    def test_a_question_comes_first(self, at, call, db):
        at(days=1)
        results = automation.only_results(content.current.results[NEW_SEASON])
        call(automation.ask, db, {**results, "teams": results["teams"][1:]}, ["Borta ur tabellen: Mjällby AIF"])
        at(days=20)
        assert not content.current.is_locked(NEW_SEASON)
        question = call(db["approvals"].find_one, {"status": "waiting"})
        call(automation.decide, db, question["_id"], False, "Olga Ägare")
        at(days=21)
        assert content.current.is_locked(NEW_SEASON)

    def test_somebody_wants_to_wait(self, at, call, db, log):
        at(days=1)
        call(season_change.keep_open, db, NEW_SEASON, "Olga Ägare")
        assert log()[-1] == f"Säsongen {NEW_SEASON} låses inte av sig själv"
        at(days=100)
        assert content.current.is_over(NEW_SEASON) and not content.current.is_locked(NEW_SEASON)
        call(season_change.lock, db, NEW_SEASON, "Olga Ägare")
        assert content.current.is_locked(NEW_SEASON)
        call(season_change.keep_open, db, NEW_SEASON, "Olga Ägare")
        assert log()[-1] == f"Säsongen {NEW_SEASON} är upplåst"
        assert content.current.results[NEW_SEASON]["weights"]["Allsvenskan"] == 3.0  # So that nothing moves

    def test_the_next_season_has_begun(self, going_on, morning, call, db):
        """Although a match is missing in the one before. It has had all winter to come."""
        assert not content.current.is_over(PLAYED_SEASON)
        morning(5, 23, aik=1)
        assert content.current.is_over(PLAYED_SEASON)
        call(season_change.end_seasons, db)
        assert content.current.is_locked(PLAYED_SEASON) and not content.current.is_over(NEW_SEASON)

    def test_only_a_name_can_change(self, call, db):
        """In a season that is locked"""
        results, place = automation.only_results(content.current.results[PLAYED_SEASON]), find("aik", PLAYED_SEASON)["rank"]

        def change(**changes):
            teams = [team | changes if team["team_name"] == "AIK" else team for team in results["teams"]]
            call(automation.publish_season, db, {**results, "teams": teams}, "Automatiken", "Ett test.")
        change(team_name="AIK Fotboll")
        assert find("aik-fotboll", PLAYED_SEASON)["rank"] == place
        with pytest.raises(automation.SeasonLocked, match=f"Säsongen {PLAYED_SEASON} är låst."):
            change(wins=30)
        assert find("aik-fotboll", PLAYED_SEASON)["wins"] != 30 and content.current.is_locked(PLAYED_SEASON)
