"""
Tests which teams are the same club: one that changes its name, goes into another one, or is written in another way.

The teams are the real ones. Team TG became Umeå FF before 2026, and register.py has known that from the beginning.
IF Sylvia is not in the tables for 2026, although it was not relegated. What the admin panel does is in test_admin.py.
"""
import copy
from itertools import permutations

import httpx
import pytest

import automation
import content
import questions
import recognize
import register
import social
from clubs import FACTS, make_slug
from conftest import NEW_SEASON, PLAYED_SEASON
from register import KNOWN, Register, link_key

LAST_YEAR = PLAYED_SEASON - 1


def renamed(*names) -> dict:
    """The links for a club that has been called all of these: "Team TG", 2026, "Umeå FF", 2028, "Umeå" """
    links = {}
    for old, season, new in zip(names[::2], names[1::2], names[2::2]):
        link = register.new_name(make_slug(old), old, f"{old}!", make_slug(new), new, f"{new}!", season)
        links[link_key(make_slug(old), season)] = link
    return links


def describe(names) -> list:
    return [(name.name, name.since, name.until) for name in names]


class TestRegister:

    def test_three_names(self):
        """It does not matter in which order somebody has said it"""
        for links in permutations(renamed("Team TG", 2026, "Umeå FF", 2028, "Umeå").items()):
            club = Register(dict(links), {}, {})
            assert {club.now(team_id) for team_id in ("team-tg", "umea-ff", "umea")} == {"umea"}
            assert describe(club.names_of("team-tg")) == [("Team TG", None, 2025), ("Umeå FF", 2026, 2027), ("Umeå", 2028, None)]
            assert [name.name for name in club.former("umea")] == ["Umeå FF", "Team TG"]
            names = [club.name_in("umea", season) for season in (2019, 2025, 2026, 2027, 2028, 2030)]
            assert [name.name for name in names] == ["Team TG", "Team TG", "Umeå FF", "Umeå FF", "Umeå", "Umeå"]
            assert names[0].short_name == "Team TG!"
            assert club.moved() == {"team-tg": "umea", "umea-ff": "umea"}
            assert club.is_in_order("umea")

    def test_back_to_the_old_name(self):
        club = Register(renamed("Team TG", 2026, "Umeå FF", 2028, "Team TG"), {}, {})
        assert (club.now("umea-ff"), club.now("team-tg")) == ("team-tg", "team-tg")
        assert describe(club.names_of("umea-ff")) == [("Team TG", None, 2025), ("Umeå FF", 2026, 2027), ("Team TG", 2028, None)]

    def test_a_name_that_was_never_used(self):
        """It is only an address. Somebody may have written it by mistake."""
        for links in permutations(renamed("Team TG", 2026, "Umea FF", 2026, "Umeå").items()):
            club = Register(dict(links), {}, {})
            assert (club.now("team-tg"), club.now("umea-ff")) == ("umea", "umea")
            assert describe(club.former("umea")) == [("Team TG", None, 2025)]
            assert club.name_in("umea", 2026).name == "Umeå"

    def test_the_wrong_order(self):
        assert not Register(renamed("Team TG", 2028, "Umeå FF") | renamed("Umeå FF", 2026, "Umeå"), {}, {}).is_in_order("umea")

    def test_a_new_club_with_the_name_that_another_one_has_left(self):
        """They are in the same table, so they are two clubs"""
        tables = {2025: {"team-tg"}, 2026: {"umea-ff"}, 2027: {"umea-ff", "team-tg"}, 2028: {"team-tg"}}
        club = Register(renamed("Team TG", 2026, "Umeå FF"), {}, tables)
        assert [club.in_season("team-tg", season) for season in (2025, 2027, 2028)] == ["umea-ff", "team-tg-ny", "team-tg-ny"]
        assert club.in_season("umea-ff", 2027) == "umea-ff"
        assert club.now("team-tg") == "umea-ff"  # The old addresses still go to the club that had them

    def test_somebody_does_not_agree(self):
        """None is what the panel saves when a link that we have known from the beginning is wrong"""
        assert Register(KNOWN, {}, {}).now("team-tg") == "umea-ff"
        club = Register(KNOWN | {"team-tg-2026": None}, {}, {})
        assert (club.now("team-tg"), club.now("ariana-fc")) == ("team-tg", "afc-malmo")

    @pytest.mark.parametrize("followers, followed", [(True, "umea"), (False, "ifk-umea")])
    def test_a_club_that_goes_into_another_one(self, followers, followed):
        """Which has another name after that. The first one still has a page of its own."""
        link = register.merged("ifk-umea", "umea-ff", 2027, followers, years=False)
        club = Register(renamed("Umeå FF", 2028, "Umeå") | {"ifk-umea-2027": link}, {}, {})
        assert (club.now("ifk-umea"), club.followed_as("ifk-umea")) == ("ifk-umea", followed)
        assert ("ifk-umea" in club.moved()) == followers
        assert club.joined("umea") == [link] and club.joined("ifk-umea") == []
        assert club.why_gone("ifk-umea", 2027) == link
        assert club.why_gone("ifk-umea", 2028) is None

    def test_two_that_have_gone_into_each_other(self):
        """Nobody can save that in the panel, but if it is there the site must not stop"""
        links = {"a": register.merged("a", "b", 2026, True, False), "b": register.merged("b", "a", 2026, True, False)}
        assert Register(links, {}, {}).followed_as("a") in ("a", "b")

    def test_another_way_to_write_a_name(self):
        club = Register(renamed("Team TG", 2026, "Umeå FF"), {"tg": "team-tg", "umea": "umea-ff", "osk": "orebro-sk"}, {})
        assert [club.now(team_id) for team_id in ("tg", "umea", "osk", "aik")] == ["umea-ff", "umea-ff", "orebro-sk", "aik"]
        assert club.moved() == {"osk": "orebro-sk", "team-tg": "umea-ff", "tg": "umea-ff", "umea": "umea-ff"}
        assert describe(club.names_of("orebro-sk")) == [("", None, None)]


# --- What visitors get ---

@pytest.fixture
def latest():
    """There is nothing about the season that has not started, as on the site"""
    content.current.results.pop(NEW_SEASON)
    content.current.__post_init__()


@pytest.fixture
def say(call, db):
    """What somebody has said about a club, as the panel saves it. None is that a known link is wrong."""
    def save(link, key=""):
        call(recognize.save, db, f"links.{key or link_key(link['old'], link['season'])}", link)
    return save


@pytest.fixture
def merge(latest, say):
    def go_into(followers=True, years=False):
        say(register.merged("if-sylvia", "lindo-ff", PLAYED_SEASON, followers, years))
    return go_into


@pytest.fixture
def page(api_client):
    """What the page of a team shows"""
    return lambda team_id: api_client.get(f"/api/teams/{team_id}").json()


def years(page) -> list:
    return [(year["season"], year.get("name"), year["rank"]) for year in page["history"]]


class TestVisitors:

    def test_each_season_has_the_name_of_that_year(self, api_client, page):
        """The address and everything that we know about the club are the same"""
        now, then = page("umea-ff"), page(f"umea-ff?season={LAST_YEAR}")
        assert (now["team"]["team_name"], then["team"]["team_name"]) == ("Umeå FF", "Team TG")
        assert (now["team"]["team_id"], then["team"]["team_id"]) == ("umea-ff", "umea-ff")
        assert now["team"]["town"] == then["team"]["town"] == "Umeå"
        assert now["former"] == [{"name": "Team TG", "until": LAST_YEAR}]
        assert years(now) == [(PLAYED_SEASON, None, 132), (LAST_YEAR, "Team TG", 144)]
        assert ("former" in then, then["renamed"]) == (False, {"name": "Umeå FF", "season": PLAYED_SEASON})
        table = api_client.get(f"/api/marathon-table?season={LAST_YEAR}&per_page=200").json()["entries"]
        assert [team["team_name"] for team in table if team["team_id"] == "umea-ff"] == ["Team TG"]

    def test_the_old_addresses_still_work(self, api_client, page):
        assert page("team-tg") == page("umea-ff")
        assert api_client.get("/api/teams?ids=team-tg,umea-ff").json()["teams"][0]["team_id"] == "umea-ff"
        assert len(api_client.get("/api/teams?ids=team-tg,umea-ff").json()["teams"]) == 1
        shirt = page("umea-ff")["history"][1]["shirt"]
        old, new = (api_client.get(f"/api/shirts/row/{address}") for address in (shirt.replace("umea-ff", "team-tg"), shirt))
        assert (old.status_code, old.content) == (200, new.content)

    def test_most_teams_have_only_had_one_name(self, page):
        assert not {"former", "joined", "merged", "renamed"} & set(page("aik"))

    @pytest.mark.parametrize("query, found", [
        ("team tg", [("umea-ff", "Team TG")]), ("internazionale", [("fc-stockholm", "Stockholm Internazionale")]),
        ("ariana", [("afc-malmo", "Ariana FC")]), ("umeå ff", [("umea-ff", None)]), ("m tg", []),
    ])
    def test_search(self, api_client, query, found):
        """The old name is in the answer if that is what somebody has written"""
        results = api_client.get("/api/search-teams", params={"q": query}).json()["results"]
        assert [(team["team_id"], team.get("former")) for team in results] == found

    def test_the_team_that_has_the_name_today_is_first(self, api_client):
        results = api_client.get("/api/search-teams?q=stockholm").json()["results"]
        assert "fc-stockholm" in [team["team_id"] for team in results] and not any("former" in team for team in results)

    def test_a_headline_with_the_old_name(self):
        items = [{"title": "Team TG byter namn"}, {"title": "Ariana FC värvar"}, {"title": "Umeå FF värvar"}]
        found = content.with_teams(items, lambda item: item["title"])["items"]
        assert [item["teams"] for item in found] == [["umea-ff"], ["afc-malmo"], ["umea-ff"]]

    def test_what_to_do_with_saved_ids(self, api_client, merge):
        """For the browser, which has the followed teams"""
        moved = api_client.get("/api/seasons").json()["moved"]
        assert moved == {"ariana-fc": "afc-malmo", "stockholm-internazionale": "fc-stockholm", "team-tg": "umea-ff"}
        merge()
        assert api_client.get("/api/seasons").json()["moved"] == moved | {"if-sylvia": "lindo-ff"}

    def test_a_club_that_has_gone_into_another_one(self, page, merge):
        merge()
        old, new = page("if-sylvia"), page("lindo-ff")
        assert old["merged"] == {"team_id": "lindo-ff", "team_name": "Lindö FF", "season": PLAYED_SEASON}
        assert new["joined"] == [{"team_id": "if-sylvia", "team_name": "IF Sylvia", "season": PLAYED_SEASON}]
        assert (years(old), years(new)) == ([(2026, None, None), (2025, None, 59)], [(2026, None, 138), (2025, None, None)])

    def test_the_years_can_be_shown_there_too(self, page, merge):
        merge(years=True)
        assert years(page("lindo-ff")) == [(2026, None, 138), (2025, "IF Sylvia", 59)]
        assert years(page("if-sylvia")) == [(2026, None, None), (2025, None, 59)]

    def test_a_club_that_has_been_gone_for_years(self, call, db, page, merge):
        """There is nothing to say about the seasons when there was no such club"""
        merge()
        call(automation.save_season, db, automation.only_results(content.current.results[PLAYED_SEASON]) | {"season": NEW_SEASON},
             "Automatiken", "ett test")
        assert years(page("if-sylvia")) == [(2026, None, None), (2025, None, 59)]
        assert [year for year, _, _ in years(page("bergdalens-ik"))] == [2027, 2026, 2025]  # It can come back

    def test_a_name_that_begins_next_year(self, latest, page, say):
        """The club is called what it was when the season was played, and the page says what comes"""
        say(register.new_name("aik", "AIK", "AIK", "aik-solna", "AIK Solna", "Solna", NEW_SEASON))
        shown = page("aik")
        assert (shown["team"]["team_id"], shown["team"]["team_name"]) == ("aik-solna", "AIK")
        assert shown["renamed"] == {"name": "AIK Solna", "season": NEW_SEASON}
        assert (shown["team"]["town"], shown["arena"]) == (FACTS["aik"]["town"], FACTS["aik"]["arena"])

    def test_what_somebody_changed_before_the_club_got_a_new_name(self, call, db, latest, page, say):
        """It still counts, but the name was the old one"""
        call(recognize.save, db, "facts.aik", {"name": "Allmänna Idrottsklubben", "town": "Råsunda", "short_name": "Gnaget"})
        say(register.new_name("aik", "AIK", "AIK", "aik-solna", "AIK Solna", "Solna", PLAYED_SEASON))
        shown = page("aik")
        assert [shown["team"][key] for key in ("team_name", "short_name", "town")] == ["AIK Solna", "Solna", "Råsunda"]
        assert years(shown)[1][1] == "AIK"
        say(None, "aik-2026")
        assert page("aik")["team"]["team_name"] == "Allmänna Idrottsklubben"

    def test_nothing_has_moved_when_a_link_is_gone(self, call, db, latest, api_client, page, say):
        """Then it is two clubs again, as before"""
        before = page("umea-ff"), page("if-sylvia"), page("lindo-ff")
        say(register.merged("if-sylvia", "lindo-ff", PLAYED_SEASON, True, True))
        say(None, "team-tg-2026")
        assert (page("team-tg")["team"]["team_name"], page("umea-ff")["team"]["is_new"]) == ("Team TG", True)
        for path in (f"links.if-sylvia-{PLAYED_SEASON}", "links.team-tg-2026"):
            call(recognize.save, db, path, recognize.NOTHING)
        assert (page("umea-ff"), page("if-sylvia"), page("lindo-ff")) == before


class TestFollowers:
    """What somebody has saved is never changed. It is looked up when it is read."""

    @pytest.fixture
    def anna(self, api_client, open_accounts):
        account = {"email": "anna@example.com", "password": "ett långt lösenord", "name": "Anna"}
        assert api_client.post("/api/auth/register", json=account).status_code == 200
        headers = {"X-Session-Token": api_client.post("/api/auth/login", json=account).json()["session_token"]}

        def send(what, team_id):
            return api_client.post(f"/api/user/{what}-team", json={"team_id": team_id}, headers=headers).status_code
        return send

    def saved(self, call, db):
        return call(db["users"].find_one, {"_id": "anna@example.com"})["followed_teams"]

    def test_an_account(self, call, db, anna):
        """With a team that somebody began to follow when it had another name"""
        assert (anna("follow", "team-tg"), anna("follow", "aik"), anna("follow", "x")) == (200, 200, 404)
        assert self.saved(call, db) == ["umea-ff", "aik"]
        call(db["users"].update_one, {"_id": "anna@example.com"}, {"$set": {"followed_teams": ["team-tg", "umea-ff", "aik"]}})
        assert anna("unfollow", "umea-ff") == 200
        assert self.saved(call, db) == ["aik"]

    def test_a_club_that_has_gone_into_another_one(self, call, db, anna, merge):
        anna("follow", "if-sylvia")
        merge()
        assert self.saved(call, db) == ["if-sylvia"]
        assert anna("unfollow", "lindo-ff") == 200
        assert self.saved(call, db) == []

    @pytest.mark.parametrize("followed", ["team-tg", "Umeå FF"])
    def test_a_notification(self, api_client, network, play, run, call, db, followed):
        """To a phone that has the old id, or the name"""
        phone = {"_id": "ExponentPushToken[a]", "team_ids": [followed], "enabled": True}
        call(db["push_tokens"].insert_one, phone)
        run("notiser")
        play("umea-ff")
        assert run("notiser")["status"] == "ok"
        assert [push["to"] for push in network.pushes] == ["ExponentPushToken[a]"]
        assert "Umeå FF" in str(network.pushes[0])

    def test_a_phone_says_which_teams_it_wants(self, api_client, call, db):
        body = {"push_token": "ExponentPushToken[a]", "team_ids": ["team-tg", "umea-ff", "aik"]}
        assert api_client.post("/api/notifications/register", json=body).status_code == 200
        assert call(db["push_tokens"].find_one, {})["team_ids"] == ["aik", "umea-ff"]

    def test_the_app_asks_for_what_is_new(self, api_client, play):
        """The app has the old id, and the numbers that it saw the last time"""
        first = api_client.post("/api/notifications/check-updates", json={"team_ids": ["team-tg"]}).json()
        assert [team["team"] for team in first["seen"]["teams"]] == ["umea-ff"]
        first["seen"]["teams"][0]["team"] = "team-tg"
        play("umea-ff")
        again = api_client.post("/api/notifications/check-updates", json={"team_ids": ["team-tg"], "seen": first["seen"]}).json()
        assert len(again["updates"]) == 1


# --- When a new season begins ---

ARTICLE = ("{{Infobox|namn=Lindö FF}}\n'''Lindö FF''' är en [[fotboll]]sklubb i [[Norrköping]].<ref>NT</ref> "
           "Klubben hette '''IF Sylvia''' till och med 2025. Hemmaplanen är Lindö IP.")


@pytest.fixture
def play_as(call, db, latest, going_on):
    """Other names in the tables for a season. None is a team that is not there."""
    def save(names, season=PLAYED_SEASON):
        results = automation.only_results(content.current.results[PLAYED_SEASON])
        teams = [{**team, "team_name": names.get(team["team_name"], team["team_name"])} for team in results["teams"]]
        teams = [team for team in teams if team["team_name"]]
        call(automation.publish_season, db, {**results, "season": season, "teams": teams}, "Automatiken", "Ett test.")
    return save


@pytest.fixture
def know(call, db, latest):
    """Facts about a team"""
    return lambda team_id, **facts: call(recognize.save, db, f"facts.{team_id}", FACTS.get(team_id, {}) | facts)


def titles() -> list:
    return [question.title for question in questions.find_team_questions()]


def asked_about(title: str) -> questions.Question:
    return next(question for question in questions.find_team_questions() if question.title == title)


MISSING = "Vart tog IF Sylvia vägen?"
SAME_CLUB = "Heter IF Sylvia numera Lindö FF?"


class TestQuestions:

    def test_as_it_is_today(self, clock, latest):
        """One team is gone without a reason, and the rest of them were relegated"""
        assert titles() == [MISSING, "Är Umeå FC Akademi andralaget till Umeå FC?",
                            "Är IF Karlstad 2 andralaget till IF Karlstad?"]
        relegated, others = recognize.gone_teams(PLAYED_SEASON)
        assert (len(relegated), [team["team_name"] for team in others]) == (15, ["IF Sylvia"])
        assert {recognize.place_in_series(team, LAST_YEAR) for team in relegated} == {(12, 14), (13, 14), (14, 14)}
        question = asked_about(MISSING)
        assert (question.url, question.answer, question.years) == ("/admin/godkann/lag/if-sylvia", None, (2025, 2026))
        assert question.why == ("laget kom trea i division 2 Södra Svealand 2025 och åkte alltså inte ur. Ändå finns det inte i "
                                "tabellerna för 2026.")

    @pytest.mark.parametrize("name, why", [
        ("Trelleborgs FF", "laget kom på plats 15 i Superettan 2025. Åkte det ur borde det finnas i Ettan, men det finns inte "
                           "alls i tabellerna för 2026."),
        ("Gottne IF", "laget kom nia i division 2 Norrland 2025. Åkte det inte ur i kvalet borde det finnas kvar, men det "
                      "finns inte i tabellerna för 2026."),
    ])
    def test_why_somebody_has_to_answer(self, clock, play_as, name, why):
        """It depends on where the team should be instead"""
        play_as({name: None})
        assert asked_about(f"Vart tog {name} vägen?").why == why

    def test_a_season_that_comes_in_parts(self, call, db, latest):
        """Nobody is missing before all the divisions are there"""
        results = automation.only_results(content.current.results[PLAYED_SEASON])
        nothing = dict.fromkeys(("wins", "draws", "losses", "goals_for", "goals_against"), 0)
        teams = [team | nothing for team in results["teams"] if team["team_name"] != "AIK"]
        for division in ("Allsvenskan", "Superettan", "Division 1"):
            assert recognize.compared_season() in (PLAYED_SEASON, None)
            here = [team for team in teams if division == team["division"] or team["division"] == "Allsvenskan"]
            call(automation.publish_season, db, {**results, "season": NEW_SEASON, "teams": here, "scorers": []}, "Automatiken", "")
            assert (recognize.compared_season(), titles()[:-2]) == (None, [])
        call(automation.publish_season, db, {**results, "season": NEW_SEASON, "teams": teams, "scorers": []}, "Automatiken", "")
        assert recognize.compared_season() == NEW_SEASON
        assert titles()[0] == "Vart tog AIK vägen?"  # Nobody asks about IF Sylvia any more

    @pytest.mark.parametrize("facts, other, title, why", [
        ({"town": "Norrköping"}, "Lindö FF", SAME_CLUB, "och kommer också från Norrköping."),
        ({}, "Norrköpings FC", "Heter IF Sylvia numera Norrköpings FC?", "och har Norrköping i namnet."),
        ({}, "Sylvia FF", "Heter IF Sylvia numera Sylvia FF?", "och namnen liknar varandra."),
        ({"town": "Lund", "position": [55.7, 13.2]}, "Sylvia FF", MISSING, ""),  # Far away
        ({}, "Sylten FF", MISSING, ""),
    ])
    def test_what_two_teams_have_in_common(self, play_as, know, facts, other, title, why):
        """The code never decides anything. It only finds something to ask about."""
        play_as({"Lindö FF": other})
        know(make_slug(other), **{"town": "", "position": None} | facts)
        assert titles()[0] == title
        if why:
            question = asked_about(title)
            assert why in question.why[1] and question.no_url == "/admin/godkann/lag/if-sylvia"
            assert question.team_ids == ["if-sylvia", make_slug(other)]

    def test_two_that_it_can_be(self, know):
        """Then nobody can say which"""
        for team_id in ("lindo-ff", "karlslunds-if"):
            know(team_id, town="Norrköping")
        assert titles()[0] == MISSING

    def test_a_second_team_is_another_team(self, know):
        know("if-sylvia", town="Karlstad", position=FACTS["if-karlstad"]["position"])
        assert titles()[0] == MISSING

    def test_never_the_same_for_two(self, play_as, know):
        play_as({"IFK Norrköping": None})
        know("lindo-ff", town="Norrköping")
        know("ifk-norrkoping", town="Norrköping")
        assert titles()[:2] == ["Vart tog IFK Norrköping vägen?", MISSING]

    @pytest.mark.parametrize("article, title", [
        (ARTICLE, SAME_CLUB),
        ("Lindö FF, tidigare IF Sylvia, spelar i division 2.", SAME_CLUB),
        ("Lindö FF möter IF Sylvia varje år.", MISSING),
        ("Lindö FF hette IF Sylvias Vänner.", MISSING),
        ("<!-- Lindö FF hette IF Sylvia -->", MISSING),
    ])
    def test_a_tip_from_wikipedia(self, network, latest, call, db, article, title):
        """It is only shown with the question. There is one request, however many times somebody looks."""
        network.articles = {"Lindö FF": article}
        for _ in range(2):
            call(recognize.look_up, db)
        assert (titles()[0], len(network.asked_articles), len(network.asked_articles[0])) == (title, 1, 16)
        if title == SAME_CLUB:
            question = asked_about(title)
            assert question.text == "Wikipedia nämner båda namnen."
            assert question.links == [("Läs på Wikipedia", "https://sv.wikipedia.org/wiki/Lind%C3%B6_FF")]
            assert question.why[2].startswith("Wikipedia skriver: ”") and "IF Sylvia" in question.why[2]
            assert not {"{", "[", "<", "'"} & set(question.why[2])
        else:
            assert "Wikipedia ger inget svar" in asked_about(title).why

    @pytest.mark.parametrize("answer", [httpx.Response(429), httpx.Response(200, text="<p>Sorry</p>"), httpx.Response(200, json={})])
    def test_wikipedia_does_not_answer(self, network, latest, call, db, answer):
        """It is asked again the next morning, and nobody has to do anything"""
        network.articles = answer
        call(recognize.look_up, db)
        assert "tips" not in content.current.settings and "Wikipedia" not in asked_about(MISSING).why
        network.articles = {"Lindö FF": ARTICLE}
        call(recognize.look_up, db)
        assert titles()[0] == SAME_CLUB

    def test_nobody_is_missing(self, network, call, db):
        """Then there is nothing to look for"""
        call(recognize.look_up, db)
        assert network.asked_articles == []


class TestClubIds:

    def test_the_files(self):
        """Every club has one, and it is never the same for two"""
        ids = [facts["club_id"] for facts in FACTS.values()]
        assert sorted(ids) == [f"c{number:05}" for number in range(1, len(ids) + 1)]
        assert set(FACTS) == {content.id_now(make_slug(team["team_name"])) for season in content.current.results.values()
                              for team in season["teams"]}

    def log(self, call, db):
        return [change["text"] for change in call(db["changes"].find({}).sort("at", 1).to_list)]

    def test_new_teams(self, call, db, play_as):
        play_as({"AIK": "Nya Laget", "Gais": "Andra Laget"})
        call(recognize.give_club_ids, db)
        assert [content.current.club_id(team_id) for team_id in ("andra-laget", "nya-laget")] == ["c00165", "c00166"]
        assert "Två nya lag har fått ett eget klubb-id." in self.log(call, db)
        play_as({"Nya Laget": "AIK", "Andra Laget": "Gais"})
        play_as({"AIK": "Tredje Laget"})
        call(recognize.give_club_ids, db)
        assert content.current.club_id("tredje-laget") == "c00167"  # Nobody gets an old one
        assert "Tredje Laget har fått ett eget klubb-id." in self.log(call, db)

    def test_a_new_team_that_can_be_an_old_club(self, call, db, play_as, know, say):
        """It has to wait for the answer. If it is the same club it has one already."""
        play_as({"Lindö FF": "Norrköpings FC"})
        call(recognize.give_club_ids, db)
        assert content.current.club_id("norrkopings-fc") == ""
        say(recognize.renamed("if-sylvia", "norrkopings-fc", "Norrköpings FC", "", PLAYED_SEASON))
        assert content.current.club_id("norrkopings-fc") == content.current.club_id("if-sylvia") == FACTS["if-sylvia"]["club_id"]
        assert "club_ids" not in content.current.settings
        call(recognize.save, db, f"links.if-sylvia-{PLAYED_SEASON}", register.gone("if-sylvia", PLAYED_SEASON))
        assert content.current.club_id("norrkopings-fc") == "c00165"

    def test_two_clubs_that_were_the_same(self, latest, say):
        """The first one counts, and the other one is not given to anybody else"""
        say(register.new_name("if-sylvia", "IF Sylvia", "Sylvia", "lindo-ff", "Lindö FF", "", PLAYED_SEASON))
        assert content.current.club_id("lindo-ff") == min(FACTS[team_id]["club_id"] for team_id in ("if-sylvia", "lindo-ff"))

    def test_visitors_never_see_them(self, api_client):
        for path in ("teams/aik", "marathon-table", "search-teams?q=aik", "teams?ids=aik"):
            assert "club_id" not in api_client.get(f"/api/{path}").text


def test_the_list_of_changes_when_a_season_begins(call, db, play_as):
    """How many teams that we knew, and where the others went"""
    out = [team["team_name"] for team in content.get_entries("teams", PLAYED_SEASON, "Division 2")
           if team["league_group"] == "Norrland"][-3:]
    play_as(dict(zip(out, ("Nya Ettan", "Nya Tvåan", "Nya Trean"))), NEW_SEASON)
    log = [change["text"] for change in call(db["changes"].find({}).to_list)]
    assert f"Säsongen {NEW_SEASON} är upplagd. 145 av 148 lag kändes igen på namnet." in log
    assert "Tre lag åkte ur division 2. Deras sidor ligger kvar." in log


@pytest.mark.parametrize("spelling", [None, "Kalmar"])
def test_a_county_with_the_name_of_a_team(latest, spelling):
    """A post about the county is still about the county"""
    content.current.settings["spellings"] = [{"spelling": spelling, "name": "Kalmar FF"}] if spelling else []
    content.current.__post_init__()
    template = social.TEMPLATES["bast-i-lanet"]
    assert social.find(template, "kalmar").value == "kalmar"
    others = [choice.value for choice in template.in_turn() if choice.value != "orebro"]
    assert social.pick(template, others, "2027-10") == "orebro"


def test_a_post_from_before_the_club_changed_its_name():
    """It is still about the same team, and the others come first the next time"""
    template = social.TEMPLATES["veckans-troja"]
    assert social.find(template, "team-tg").value == "umea-ff"
    teams = [choice.value for choice in template.in_turn()]
    used = ["team-tg", *(team for team in teams if team not in ("umea-ff", "aik"))]
    assert (social.pick(template, used, "2027-10"), social.pick(template, [*used, "aik"], "2027-10")) == ("aik", "umea-ff")
    rivals = social.find(social.TEMPLATES["rival"], "aik.team-tg", [9, 8])
    assert (rivals.value, [team["team_name"] for team in rivals.about]) == ("aik.umea-ff", ["AIK", "Umeå FF"])
