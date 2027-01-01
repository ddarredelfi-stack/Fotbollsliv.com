"""
Tests the admin panel the way a browser uses it: open a page, send a form and see what visitors get after that.
"""
import html
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import unquote

import httpx
import pytest

import accounts
import admin
import admin_clubs
import admin_content
import admin_google
import admin_seasons
import admin_social
import admin_teams
import automation
import colors
import content
import database
import google_numbers
import notifications
import register
import season_change
import server
import social
import swedish
from conftest import NEW_SEASON, PLAYED_SEASON

CODE = "a-long-code-for-the-tests"
PASSWORD = "ett långt lösenord"
OWNER, EDITOR, VISITOR = "owner@example.com", "editor@example.com", "visitor@example.com"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
OPEN_TO_ALL = {"/admin/logga-in", "/admin/logga-ut", "/admin/start"}


def text(response) -> str:
    """What somebody reads on the page"""
    main = re.search(r"<main.*</main>", response.text, re.DOTALL)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", main[0])).split())


class Fields(HTMLParser):
    def __init__(self, form: str):
        super().__init__()
        self.values, self.field, self.is_text = {}, None, False
        self.feed(form)

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        name, value = attributes.get("name"), attributes.get("value") or ""
        if tag == "option":
            if self.field and ("selected" in attributes or self.field not in self.values):  # The first one is chosen
                self.values[self.field] = value
        elif not name or "form" in attributes or "disabled" in attributes:  # The first ones belong to another form
            return
        elif tag == "input" and (attributes.get("type") not in ("checkbox", "radio") or "checked" in attributes):
            self.values[name] = value
        elif tag == "select":
            self.field = name
        elif tag == "textarea":
            self.field, self.is_text, self.values[name] = name, True, ""

    def handle_data(self, data):
        if self.is_text:
            self.values[self.field] += data

    def handle_endtag(self, tag):
        if tag in ("select", "textarea"):
            self.field, self.is_text = None, False


def form_on(response) -> dict:
    """What a browser sends from the first form on a page when nobody has changed anything in it"""
    return Fields(re.search(r"<main.*?<form[^>]*>(.*?)</form>", response.text, re.DOTALL)[1]).values


def made_password(response) -> str:
    """A new one is shown once, on the page that comes when it has been made"""
    return re.search(r"\b[a-z2-9]{4}(-[a-z2-9]{4}){3}\b", text(response))[0]


def play_as(call, db, name, **changes):
    """Change the results of a team in the season that is shown"""
    results = automation.only_results(content.current.results[PLAYED_SEASON])
    teams = [team | changes if team["team_name"] == name else team for team in results["teams"]]
    assert teams != results["teams"]
    call(automation.save_season, db, {**results, "teams": teams}, "Automatiken", "ett test")


@pytest.fixture(autouse=True)
def connected_to_google(monkeypatch):
    """So that it is nothing to do. How somebody does it is in test_google.py."""
    monkeypatch.setattr(google_numbers, "is_connected", lambda state: True)


@pytest.fixture
def browser(api_client, db, clock, monkeypatch):
    """Browsers say where a form was sent from"""
    # The real one is slow on purpose, and test_api.py uses it
    monkeypatch.setattr(accounts, "hash_password", lambda password, salt: salt + password.encode())
    api_client.headers["Sec-Fetch-Site"] = "same-origin"
    yield api_client
    del api_client.headers["Sec-Fetch-Site"]
    api_client.cookies.clear()


@pytest.fixture
def log_in(browser, call, db):
    """Create an account with a role, and log in with it"""
    def create_and_log_in(email, name, role):
        call(admin.set_panel_user, db, name, email, PASSWORD, role)
        browser.cookies.clear()
        response = browser.post("/admin/logga-in", data={"email": email, "password": PASSWORD})
        assert response.url.path == "/admin"
        return browser
    return create_and_log_in


@pytest.fixture
def owner(log_in):
    return log_in(OWNER, "Olga Ägare", "owner")


@pytest.fixture
def visitor(api_client, open_accounts):
    """Somebody with an ordinary account in the app"""
    account = {"email": VISITOR, "password": PASSWORD, "name": "Vera"}
    assert api_client.post("/api/auth/register", json=account).status_code == 200
    return api_client.post("/api/auth/login", json=account).json()["session_token"]


def pages(router, method):
    """The addresses of all pages, with something in the place of the parameters"""
    for route in router.routes:
        if method in route.methods:
            yield re.sub(r"{season}", str(PLAYED_SEASON), re.sub(r"{(?!season)\w+}", "x", route.path)), route


ALL_PAGES = [(method, path, route) for method in ("GET", "POST")
             for router in (admin.router, admin_seasons.router, admin_teams.router, admin_clubs.router,
                            admin_content.router, admin_social.router, admin_google.router)
             for path, route in pages(router, method)]


# --- Who gets in ---

class TestAccess:

    @pytest.mark.parametrize("method, path", [(m, p) for m, p, _ in ALL_PAGES if p not in OPEN_TO_ALL])
    def test_every_page_needs_a_login(self, browser, method, path):
        response = browser.request(method, path, data={"x": "x"} if method == "POST" else None, follow_redirects=False)
        assert (response.status_code, response.headers["location"]) == (303, "/admin/logga-in")

    @pytest.mark.parametrize("method, path", [
        (m, p) for m, p, _ in ALL_PAGES if p.startswith(("/admin/anvandare", "/admin/installningar"))
    ])
    def test_what_an_editor_cannot_do(self, log_in, method, path):
        editor = log_in(EDITOR, "Edda", "editor")
        form = {"role": "owner", "email": OWNER} if method == "POST" else None
        assert editor.request(method, path, data=form).status_code == 403
        assert path not in editor.get("/admin").text

    def test_without_a_database(self, browser):
        """The page says what is missing"""
        server.app.dependency_overrides[database.find_db] = lambda: None
        for path in ("/admin", "/admin/logga-in", "/admin/start", "/admin/blogg"):
            response = browser.get(path)
            assert response.status_code == 503
            assert "Panelen väntar på databasen" in text(response)

    def test_a_broken_database(self, browser):
        def broken():
            raise server.PyMongoError("No servers found")

        server.app.dependency_overrides[database.find_db] = broken
        response = browser.get("/admin")
        assert (response.status_code, "Databasen svarar inte just nu" in text(response)) == (503, True)

    def test_a_visitor_cannot_log_in(self, browser, visitor):
        """Neither with the password nor with the token from the app"""
        response = browser.post("/admin/logga-in", data={"email": VISITOR, "password": PASSWORD})
        assert response.status_code == 403
        assert "Kontot har inte tillgång till panelen" in text(response)
        browser.cookies.set(admin.COOKIE, visitor, path="/admin")
        assert browser.get("/admin").url.path == "/admin/logga-in"

    def test_the_token_of_the_app_does_not_open_the_panel(self, browser, call, db, visitor):
        """Not even for somebody who has a role. That token lasts longer, and scripts on the site can read it."""
        call(db["users"].update_one, {"_id": VISITOR}, {"$set": {"role": "owner"}})
        browser.cookies.set(admin.COOKIE, visitor, path="/admin")
        assert browser.get("/admin").url.path == "/admin/logga-in"

    def test_nobody_can_give_themselves_a_role(self, api_client, open_accounts, call, db):
        account = {"email": VISITOR, "password": PASSWORD, "name": "Vera", "role": "owner"}
        api_client.post("/api/auth/register", json=account)
        assert "role" not in call(db["users"].find_one, {"_id": VISITOR})

    def test_wrong_password(self, owner):
        owner.cookies.clear()
        for _ in range(accounts.MAX_FAILED_LOGINS):
            response = owner.post("/admin/logga-in", data={"email": OWNER, "password": "gissning"})
            assert (response.status_code, "Fel e-post eller lösenord" in text(response)) == (401, True)
        response = owner.post("/admin/logga-in", data={"email": OWNER, "password": PASSWORD})
        assert (response.status_code, "För många misslyckade försök" in text(response)) == (429, True)

    @pytest.mark.parametrize("headers, allowed", [
        ({"Sec-Fetch-Site": "cross-site"}, False),
        ({"Sec-Fetch-Site": "same-site"}, False),
        ({"Sec-Fetch-Site": "", "Origin": "https://example.com"}, False),
        ({"Sec-Fetch-Site": ""}, False),
        ({"Sec-Fetch-Site": "", "Origin": "http://testserver"}, True),
    ])
    def test_a_form_on_another_site(self, owner, headers, allowed):
        """It is sent with the cookie in some browsers, so the panel looks at where it comes from"""
        response = owner.post("/admin/nodstopp", data={"stop": "true"}, headers=headers)
        assert response.status_code == (200 if allowed else 403)
        assert content.current.settings.get("paused", False) == allowed

    def test_the_session_ends(self, owner, clock):
        """Also for a copy of the cookie, which no browser throws away when the time is up"""
        token = owner.cookies[admin.COOKIE]
        for seconds, page in (admin.SESSION_SECONDS - 1, "/admin"), (2, "/admin/logga-in"):
            clock.shift(timedelta(seconds=seconds))
            owner.cookies.clear()
            owner.cookies.set(admin.COOKIE, token, path="/admin")
            assert owner.get("/admin").url.path == page

    def test_log_out(self, owner):
        """The cookie is worth nothing after that, also if somebody has a copy of it"""
        token = owner.cookies[admin.COOKIE]
        owner.post("/admin/logga-ut")
        assert admin.COOKIE not in owner.cookies
        owner.cookies.set(admin.COOKIE, token, path="/admin")
        assert owner.get("/admin").url.path == "/admin/logga-in"

    def test_the_cookie_and_the_headers(self, owner):
        """What keeps other sites, scripts and caches away"""
        login = {"email": OWNER, "password": PASSWORD}
        https = {"X-Forwarded-Proto": "https"}
        response = owner.post("/admin/logga-in", data=login, headers=https, follow_redirects=False)
        assert re.search(r"HttpOnly; Max-Age=\d+; Path=/admin; SameSite=lax; Secure", response.headers["set-cookie"])
        for path in ("/admin", "/admin/logga-in", "/admin/finns-inte", "/admin/installningar/sakerhetskopia"):
            headers = owner.get(path).headers
            assert headers["cache-control"] == "no-store"
            assert "frame-ancestors 'none'" in headers["content-security-policy"]
            assert "script-src 'self'" in headers["content-security-policy"]

    def test_unknown_pages(self, owner):
        for path in ("finns-inte", "automationer/x", "tabeller/1900", "lag/x", "blogg/x", "annonser/x"):
            response = owner.get(f"/admin/{path}")
            assert (response.status_code, "finns inte" in text(response)) == (404, True), path


class TestStart:
    """The first owner, or one who has forgotten the password"""
    FORM = {"code": CODE, "name": "Olga Ägare", "email": OWNER, "password": PASSWORD}

    @pytest.fixture(autouse=True)
    def code(self, monkeypatch):
        monkeypatch.setattr(admin, "ADMIN_SETUP_CODE", CODE)

    def test_the_first_owner(self, browser):
        response = browser.post("/admin/start", data=self.FORM)
        assert response.url.path == "/admin"
        assert text(response).startswith("Lördag 10 april Vecka 14.")

    def test_the_code_works_once(self, browser):
        browser.post("/admin/start", data=self.FORM)
        response = browser.post("/admin/start", data=self.FORM | {"email": "thief@example.com"})
        assert (response.status_code, "Startkoden är redan använd" in text(response)) == (403, True)

    def test_a_mistake_does_not_use_the_code(self, browser):
        response = browser.post("/admin/start", data=self.FORM | {"password": "för kort"})
        assert (response.status_code, "minst 12 tecken" in text(response)) == (400, True)
        assert browser.post("/admin/start", data=self.FORM).url.path == "/admin"

    @pytest.mark.parametrize("code", ["", "wrong", CODE.upper()])
    def test_wrong_code(self, browser, code):
        response = browser.post("/admin/start", data=self.FORM | {"code": code})
        assert (response.status_code, "Startkoden stämmer inte" in text(response)) == (403, True)

    @pytest.mark.parametrize("code", [None, "", "short"])
    def test_no_code_on_the_server(self, browser, code, monkeypatch):
        """Then nobody gets in this way"""
        monkeypatch.setattr(admin, "ADMIN_SETUP_CODE", code)
        assert browser.post("/admin/start", data=self.FORM | {"code": code or ""}).status_code == 403

    def test_somebody_else_registered_the_address(self, browser, api_client, open_accounts):
        """Anyone can do that in the app. They must not get into the panel when the real owner comes."""
        thief = {"email": OWNER, "password": "tjuvens lösenord", "name": "Tjuven"}
        api_client.post("/api/auth/register", json=thief)
        token = api_client.post("/api/auth/login", json=thief).json()["session_token"]
        assert browser.post("/admin/start", data=self.FORM).url.path == "/admin"
        assert api_client.get("/api/auth/me", headers={"X-Session-Token": token}).status_code == 401
        browser.cookies.clear()
        response = browser.post("/admin/logga-in", data={"email": OWNER, "password": thief["password"]})
        assert response.status_code == 401


class TestPeople:

    def test_add_and_remove_an_editor(self, owner, visitor, call, db):
        """An account from the app gets a new password, since we do not know whose it is. It is shown once."""
        page = owner.post("/admin/anvandare", data={"name": "Vera", "email": VISITOR, "role": "editor"})
        password = made_password(page)
        assert "Nytt lösenord till Vera" in text(page)
        assert password not in owner.get("/admin/anvandare").text + owner.get("/admin/logg").text
        assert call(db["users"].find_one, {"_id": VISITOR})["role"] == "editor"
        assert owner.get("/api/auth/me", headers={"X-Session-Token": visitor}).status_code == 401

        assert "Vera har inte längre tillgång" in text(owner.post("/admin/anvandare/ta-bort", data={"email": VISITOR}))
        owner.cookies.clear()
        assert owner.post("/admin/logga-in", data={"email": VISITOR, "password": password}).status_code == 403

    def test_give_an_editor_a_new_password(self, owner, call, db):
        call(admin.set_panel_user, db, "Edda", EDITOR, PASSWORD, "editor")
        new = made_password(owner.post("/admin/anvandare/losenord", data={"email": EDITOR}))
        assert call(db["users"].find_one, {"_id": EDITOR})["role"] == "editor"
        owner.cookies.clear()
        for password, status in ((PASSWORD, 401), (new, 200)):
            assert owner.post("/admin/logga-in", data={"email": EDITOR, "password": password}).status_code == status

    def test_whose_password_the_owner_cannot_change_there(self, owner, visitor):
        """Their own is on another page, where they need the old one. Visitors choose theirs."""
        for email, problem in ((OWNER, "Ditt eget lösenord byter du under Ditt konto."),
                               (VISITOR, "Personen har inte längre tillgång till panelen.")):
            assert problem in text(owner.post("/admin/anvandare/losenord", data={"email": email}))
        assert owner.get("/api/auth/me", headers={"X-Session-Token": visitor}).status_code == 200

    def test_remove_an_account(self, owner, visitor, call, db):
        """For a visitor who asks for it"""
        assert VISITOR in text(owner.get("/admin/anvandare?q=Visitor"))
        owner.post("/admin/anvandare/ta-bort", data={"email": VISITOR, "account": "true"})
        assert call(db["users"].find_one, {"_id": VISITOR}) is None
        assert owner.get("/api/auth/me", headers={"X-Session-Token": visitor}).status_code == 401
        assert VISITOR not in text(owner.get("/admin/logg"))

    def test_there_is_always_an_owner(self, owner, call, db):
        owner.post("/admin/anvandare/ta-bort", data={"email": OWNER, "account": "true"})
        owner.post("/admin/anvandare", data={"name": "O", "email": OWNER, "role": "editor"})
        assert call(db["users"].find_one, {"_id": OWNER})["role"] == "owner"

    def test_change_password(self, owner, call, db):
        """Everybody else who is logged in with the old one is logged out"""
        copy, new = owner.cookies[admin.COOKIE], "mitt nya lösenord"
        response = owner.post("/admin/konto", data={"old": "fel", "new": new})
        assert "Det nuvarande lösenordet stämmer inte." in text(response)
        response = owner.post("/admin/konto", data={"old": PASSWORD, "new": new})
        assert (response.url.path, "Lösenordet är bytt." in text(response)) == ("/admin/konto", True)
        owner.cookies.clear()
        owner.cookies.set(admin.COOKIE, copy, path="/admin")
        assert owner.get("/admin").url.path == "/admin/logga-in"
        assert owner.post("/admin/logga-in", data={"email": OWNER, "password": new}).url.path == "/admin"

    def test_what_an_editor_sees(self, log_in):
        """Not the pages that they cannot open"""
        editor = log_in(EDITOR, "Edda", "editor")
        for path in ("/admin", "/admin/mer"):
            assert "/admin/lag" in editor.get(path).text and "/admin/logg" in editor.get(path).text
            assert not re.search(r'href="/admin/(anvandare|installningar)', editor.get(path).text)


# --- What somebody has to do ---

@pytest.fixture
def known(owner, call, db, tick, monkeypatch):
    """A morning when everything has just run, and we know all that we need about the teams"""
    content.current.results.pop(NEW_SEASON)
    teams = content.get_entries("teams", PLAYED_SEASON)
    facts = {team["team_id"]: {"shirt": colors.shirt_in("#0000ff", "#ffffff"), "second_team_of": ""} for team in teams}
    monkeypatch.setattr(content, "FACTS", facts)
    monkeypatch.setattr(admin_teams, "FACTS", facts)
    checked = sorted({f"{PLAYED_SEASON} {content.series_name(team)}" for team in teams})
    link = register.gone("if-sylvia", PLAYED_SEASON)  # The only one that was not relegated
    call(db["settings"].update_one, {"_id": "site"}, {"$set": {
        "checked_tables": checked, f"links.{register.link_key('if-sylvia', PLAYED_SEASON)}": link}}, True)
    tick()
    return facts


@pytest.fixture
def todos(known, owner, call, db):
    """The list of what to do. The button on every page and the numbers in the menu must say the same."""
    def read():
        page, found = owner.get("/admin/logg").text, call(admin.find_todos, db)
        button = re.findall(r'<li><a href="(.*?)">(.*?)</a>', re.search(r"<header.*?</header>", page, re.DOTALL)[0])
        assert [(url, html.unescape(title)) for url, title in button] == [(todo.url, todo.title) for todo in found]
        menu = re.search(r"<aside.*?</aside>", page, re.DOTALL)[0]
        assert sum(map(int, re.findall(r'aria-hidden="true">(\d+)<', menu))) == sum(todo.count for todo in found)
        return [(todo.url, todo.title, todo.area) for todo in found]
    return read


class TestTodo:

    def test_nothing_to_do(self, owner, todos):
        assert todos() == []
        assert "Inget väntar på dig Resten sköter sig självt." in text(owner.get("/admin"))
        assert "Inget att göra" in owner.get("/admin/logg").text
        assert "Alla sju automationer går." in text(owner.get("/admin"))

    def test_the_schedule_has_stopped(self, owner, todos, clock, tick):
        clock.shift(timedelta(minutes=70))
        assert todos() == [("/admin/automationer", "Automatiken har stannat", "Automationer")]
        assert "Den hördes av senast i dag 05.30." in text(owner.get("/admin"))
        tick()
        assert todos() == []

    def test_the_emergency_stop(self, owner, todos, tick):
        owner.post("/admin/nodstopp", data={"stop": "true"})
        assert [title for _, title, _ in todos()] == ["Nödstoppet är på"]
        assert "Allt är stoppat" in text(owner.get("/admin"))
        assert tick(days=1) == {}
        owner.post("/admin/nodstopp", data={"stop": "false"})
        assert todos() == []
        assert set(tick(minutes=10)) == set(automation.JOBS)

    def test_an_automation_that_does_not_work(self, owner, todos, tick, network):
        """Not until it has tried a few times by itself"""
        working, network.feeds = network.feeds, dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        for _ in range(3):
            assert tick(minutes=30)["nyheter"] == "failed"
            assert todos() == []
        tick(minutes=30)
        assert todos() == [("/admin/automationer/nyheter", "Nyheter fungerar inte", "Automationer")]
        assert "Sedan i dag 06.00. Ingen av nyhetskällorna svarar." in text(owner.get("/admin"))
        assert "Sex av sju automationer går." in text(owner.get("/admin"))
        assert "Ingen av nyhetskällorna svarar." in text(owner.get("/admin/automationer/nyheter"))
        network.feeds = working
        owner.post("/admin/automationer/nyheter/kor")
        assert todos() == []

    def test_an_automation_that_is_turned_off(self, owner, todos, tick, network):
        """Somebody has chosen that, so it is nothing to do"""
        network.feeds = dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        for _ in range(4):
            tick(minutes=30)
        owner.post("/admin/automationer/nyheter/av")
        assert todos() == []
        assert "nyheter" not in tick(hours=2)

    def test_a_season_without_a_source(self, owner, no_source, todos, tick, clock):
        """Somebody has to choose where the results come from. Until then the last season is shown."""
        tick(days=1)
        assert todos() == [("/admin/kallor", f"Resultaten för {NEW_SEASON} saknar källa", "Källor")]
        page = text(owner.get("/admin"))
        assert f"Tabellen för {PLAYED_SEASON} visas så länge." in page
        assert re.search("Tabeller och skytteliga Nästa gång i morgon 05.30 Saknar källa", page)
        assert "Sex av sju automationer går." in page
        page = text(owner.get("/admin/kallor"))
        assert f"Wikipedia Avstängd Härifrån kom säsongen {PLAYED_SEASON}. Från {NEW_SEASON} hämtas inga resultat här." in page
        assert "Senaste godkända tabellen Sparad" in page  # Nobody has checked it today
        page = text(owner.get("/admin/tabeller"))
        assert "Hämta nya siffror nu" not in page and "varje morgon" not in page
        assert f"Ingen källa är kopplad för säsongen {NEW_SEASON}." in page

        owner.post("/admin/automationer/tabeller/av")  # Somebody does not want the results to come by themselves
        assert todos() == []

    def test_the_last_season_from_wikipedia(self, owner, no_source, going_on, todos, clock, call, db):
        clock.move_to(datetime(PLAYED_SEASON, 12, 29, 12, 0, tzinfo=timezone.utc))
        assert todos() == []
        assert f"Wikipedia Används för {PLAYED_SEASON}" in text(owner.get("/admin/kallor"))
        page = text(owner.get("/admin/tabeller"))
        assert "Tabellerna hämtas varje morgon." in page and "Hämta nya siffror nu" in page

        call(season_change.lock, db, PLAYED_SEASON, "Automatiken")  # Then it is time to think about the next one
        assert todos() == [("/admin/kallor", f"Resultaten för {NEW_SEASON} saknar källa", "Källor")]

    def test_what_the_change_of_seasons_waits_for(self, todos, log_in, clock, call, db, monkeypatch):
        """From a month before the first match until the season is over"""
        def on(month, day):
            clock.move_to(datetime(NEW_SEASON, month, day, 4, 30, tzinfo=timezone.utc))
            log_in(OWNER, "Olga Ägare", "owner")
            return [each for each in todos() if each[2] == "Tabeller"]

        monkeypatch.delitem(season_change.CALENDAR[NEW_SEASON], "Ettan Södra")
        assert todos() == [] == on(4, 21)
        dates = (f"/admin/tabeller/{NEW_SEASON}/datum", "Datum saknas för Ettan Södra", "Tabeller")
        assert on(4, 22) == on(5, 24) == [dates]
        assert on(5, 25) == [("/admin/tabeller", f"Inget resultat från {NEW_SEASON} har kommit", "Tabeller"), dates]
        season = automation.only_results(content.current.results[PLAYED_SEASON]) | {"season": NEW_SEASON}
        teams = [team | {"wins": 1, "draws": 0, "losses": 0} for team in season["teams"]]
        call(automation.publish_season, db, {**season, "teams": teams}, "Automatiken", "Ett test.")
        assert on(5, 26) == on(12, 3) == []
        missing = ("/admin/tabeller", f"Matcher saknas i tabellen för {NEW_SEASON}", "Tabeller")
        assert on(12, 4) == [missing]
        call(season_change.stay_on, db, PLAYED_SEASON, "Olga Ägare")
        held_back = ("/admin/tabeller", f"Sajten visar {PLAYED_SEASON}, fast {NEW_SEASON} har börjat", "Tabeller")
        assert on(12, 4) == [held_back, missing]

    def test_almost_no_room_for_more_phones(self, owner, todos, call, db, monkeypatch):
        """The owner knows before anybody gets a no"""
        monkeypatch.setattr(notifications, "MAX_PHONES", 1200)
        call(db["push_tokens"].insert_many, [{"_id": f"phone {n}", "team_ids": ["aik"]} for n in range(1079)])
        assert todos() == []
        call(db["push_tokens"].insert_one, {"_id": "one more phone", "team_ids": ["aik"]})
        full = "1\N{NO-BREAK SPACE}080 av 1\N{NO-BREAK SPACE}200 telefoner är anmälda till notiser"
        assert todos() == [("/admin/automationer/notiser", full, "Automationer")]
        assert "När det är fullt kan ingen ny telefon anmälas." in text(owner.get("/admin"))

    def test_a_silent_news_source(self, owner, todos, tick, network):
        network.feeds["www.svt.se"] = httpx.ConnectError("down")
        tick(minutes=30)
        assert todos() == []
        tick(hours=25)
        assert todos() == [("/admin/nyheter", "SVT Fotboll har inte svarat sedan i går 06.00", "Nyheter")]
        owner.post("/admin/nyheter/kallor/av", data={"name": "SVT Fotboll"})
        assert todos() == []


# --- Questions ---

class TestQuestions:

    def scored(self, client):
        content._checked_at = 0.0
        return client.get(f"/api/teams/aik?season={PLAYED_SEASON}").json()["team"]["goals_for"]

    @pytest.mark.parametrize("answer, goals", [("yes", 1), ("no", 0)])
    def test_new_tables(self, owner, going_on, todos, call, db, answer, goals):
        """The old ones are shown until somebody has answered"""
        before = self.scored(owner)
        old = automation.only_results(content.current.results[PLAYED_SEASON])
        teams = [t | {"wins": t["wins"] - 1, "goals_for": t["goals_for"] + 1} if t["team_name"] == "AIK" else t
                 for t in old["teams"]]
        new = {**old, "teams": teams}
        call(automation.ask, db, new, automation.reasons_to_ask(old, new))
        (url, title, area), = todos()
        assert (title, area) == (f"Tabellerna för {PLAYED_SEASON} väntar på ditt ja", "Godkänn")
        key = url.removeprefix("/admin/godkann#")
        for page in ("/admin", "/admin/godkann", f"/admin/godkann/{key}"):
            assert "AIK har spelat 29 matcher, förut 30" in text(owner.get(page))
        assert "Ett lag ändras" in text(owner.get(f"/admin/godkann/{key}"))
        assert self.scored(owner) == before

        response = owner.post("/admin/godkann", data={"key": key, "answer": answer, "back": "/admin"})
        assert (response.url.path, "Klart. De" in text(response)) == ("/admin", True)
        assert todos() == []
        assert self.scored(owner) == before + goals
        assert "Frågan är redan besvarad" in text(owner.post("/admin/godkann", data={"key": key, "answer": "yes"}))
        assert self.scored(owner) == before + goals
        assert f"{PLAYED_SEASON}? Olga Ägare, i dag 05.30 {'Ja' if answer == 'yes' else 'Nej'}" in text(
            owner.get("/admin/godkann?visa=klara"))

        if answer == "yes":
            version, = call(db["season_versions"].find({}).to_list)
            owner.post(f"/admin/tabeller/{PLAYED_SEASON}/tillbaka/{version['_id']}")
            assert self.scored(owner) == before

    def test_an_uneven_table(self, owner, going_on, todos, call, db):
        """A team that has played fewer matches than the others. Something can be missing in the source."""
        play_as(call, db, "AIK", wins=0)
        assert todos() == []  # Somebody has looked at that table already
        call(db["settings"].update_one, {"_id": "site"}, {"$pull": {"checked_tables": f"{PLAYED_SEASON} Allsvenskan"}})
        assert todos() == [
            (f"/admin/godkann#{PLAYED_SEASON}%20Allsvenskan", "Tabellen i Allsvenskan ser ojämn ut", "Godkänn")]
        page = owner.get("/admin/godkann")
        assert "Ett lag har spelat" in text(page) and 'href="/admin/kallor?serie=allsvenskan"' in page.text
        call(season_change.lock, db, PLAYED_SEASON, "Automatiken")  # Somebody has to open it before a result can be added
        assert f'href="/admin/tabeller/{PLAYED_SEASON}"' in owner.get("/admin/godkann").text
        owner.post("/admin/godkann", data={"key": f"{PLAYED_SEASON} Allsvenskan", "answer": "yes"})
        assert todos() == []

    @pytest.mark.parametrize("answer, second_team_of", [("yes", "aik"), ("no", "")])
    def test_a_second_team(self, owner, known, todos, call, db, answer, second_team_of):
        """The answer counts for next year too"""
        known["aik-2"] = {"shirt": known["aik"]["shirt"]}
        play_as(call, db, "Gais", team_name="AIK 2")
        gone = ("/admin/godkann/lag/gais", "Vart tog Gais vägen?", "Godkänn")  # See test_clubs.py
        assert todos() == [gone, ("/admin/godkann#andralag%20aik-2", "Är AIK 2 ett andralag?", "Godkänn")]
        owner.post("/admin/godkann", data={"key": "andralag aik-2", "answer": answer})
        assert todos() == [gone]
        assert content.current.facts["aik-2"]["second_team_of"] == second_team_of
        assert content.is_same_club({"team_id": "aik"}, {"team_id": "aik-2"}) == (answer == "yes")


# --- The teams ---

class TestTeams:

    def shirt_of(self, client, team_id):
        return client.get(f"/api/teams/{team_id}").json()["team"]

    def test_a_new_team(self, owner, todos, call, db):
        """We do not know yet where it is from, and what it looks like"""
        play_as(call, db, "Bodens BK", team_name="Nya Laget", county="")
        gone = ("/admin/godkann/lag/bodens-bk", "Vart tog Bodens BK vägen?", "Godkänn")  # See test_clubs.py
        assert todos() == [gone, ("/admin/lag?visa=farger", "Ett lag saknar färger", "Lag och tröjor"),
                           ("/admin/lag?visa=lan", "Ett lag saknar län", "Lag och tröjor")]
        page = "/admin/lag/nya-laget"
        assert "Laget har ingen färg än." in text(owner.get(page))
        form = form_on(owner.get(page)) | {"county": "Norrbotten"}
        for wrong, problem in (({"county": "Atlantis"}, "Välj ett län."), ({"name": " "}, "Fyll i lagets namn."),
                               ({"name": "Aik"}, "Det finns redan ett lag som heter Aik.")):
            assert problem in text(owner.post(page, data=form | wrong))
        assert "Nya Laget är sparat." in text(owner.post(page, data=form | {"body": "#208040"}))
        assert todos() == [gone]
        assert self.shirt_of(owner, "nya-laget")["county"] == "Norrbotten"

    def test_teams_without_colors(self, owner, known, todos):
        """Their shirts are grey until somebody has chosen, and one page leads to the next"""
        for team_id in ("bodens-bk", "aik"):
            del known[team_id]["shirt"]
        content.current.__post_init__()
        assert todos() == [("/admin/lag?visa=farger", "Två lag saknar färger", "Lag och tröjor")]
        assert "AIK och Bodens BK." in text(owner.get("/admin"))
        assert "Saknar färger 2" in text(owner.get("/admin/lag"))

        page = "/admin/lag/bodens-bk"
        grey, form = self.shirt_of(owner, "bodens-bk"), form_on(owner.get(page))
        assert grey["wall"] == colors.wall_behind(colors.UNKNOWN)
        for wrong in ({"body": "red"}, {"pattern": "dots"}):
            assert "Välj färger till tröjan." in text(owner.post(page, data=form | wrong))
        green = {"body": "#208040", "collar": "#ffffff", "cuffs": "#ffffff", "text": "#ffffff"}
        response = owner.post(page, data=form | green)
        assert (response.url.path, "Här är nästa lag utan färger." in text(response)) == ("/admin/lag/aik", True)
        assert content.current.facts["bodens-bk"]["shirt"] == green
        shown = self.shirt_of(owner, "bodens-bk")
        assert shown["wall"] == "#208040" and shown["shirt"] != grey["shirt"]
        assert 'value="#208040"' in owner.get(page).text
        assert "Från början" in text(owner.get(f"/admin/tabeller/{PLAYED_SEASON}"))  # The results are the same
        assert todos() == [("/admin/lag?visa=farger", "Ett lag saknar färger", "Lag och tröjor")]
        assert "Bodens BK har fått en ny tröja" in text(owner.get("/admin/logg"))

        # A pattern needs a second colour, and a shirt without one does not
        owner.post(page, data=form_on(owner.get(page)) | {"pattern": "stripes", "second": "#101010"})
        assert content.current.facts["bodens-bk"]["shirt"] == green | {"pattern": "stripes", "second": "#101010"}
        owner.post(page, data=form_on(owner.get(page)) | {"pattern": ""})
        assert content.current.facts["bodens-bk"]["shirt"] == green

        # Nobody has chosen the grey
        owner.post("/admin/lag/aik", data=form_on(owner.get("/admin/lag/aik")))
        assert len(todos()) == 1

    def test_a_new_name(self, owner, call, db):
        """In every season. The address, the followers and what the tables say are the same."""
        call(db["users"].insert_one, {"_id": "anna@example.com", "followed_teams": ["aik"]})
        page = "/admin/lag/aik"
        assert "AIK är sparat" not in text(owner.post(page, data=form_on(owner.get(page)) | {"name": "AIK Fotboll"}))
        for season in (PLAYED_SEASON - 1, PLAYED_SEASON):
            team = owner.get(f"/api/teams/aik?season={season}").json()["team"]
            assert (team["team_id"], team["team_name"]) == ("aik", "AIK Fotboll")
        assert "AIK" in automation.by_name(content.current.results[PLAYED_SEASON])
        assert call(db["users"].find_one, {"_id": "anna@example.com"})["followed_teams"] == ["aik"]
        assert "AIK heter AIK Fotboll" in text(owner.get("/admin/logg"))
        owner.post(page, data=form_on(owner.get(page)) | {"name": "AIK"})
        assert content.current.settings["facts"]["aik"] == {}

    def test_what_the_form_does_not_ask_about(self, owner, known):
        """It stays as it was, and only what is new is in the database"""
        shirt = {**colors.shirt_in("#d00018", "#ffffff"), "pattern": "stripes", "second": "#ffffff", "stripe": 40,
                 "sleeves": "#d00018"}
        known["aik"] = {"shirt": shirt, "short_name": "AIK", "town": "Solna", "arena": "Strawberry Arena"}
        content.current.__post_init__()
        form = {"name": "AIK", "county": "Stockholm", "pattern": "stripes", "short_name": "AIK", "town": "Solna"}
        assert "Inget var ändrat." in text(owner.post("/admin/lag/aik", data=form))
        assert "facts" not in content.current.settings
        owner.post("/admin/lag/aik", data=form | {"town": "Stockholm", "collar": "#000000"})
        assert content.current.settings["facts"] == {
            "aik": {"shirt": shirt | {"collar": "#000000"}, "town": "Stockholm"}}
        assert content.current.facts["aik"]["arena"] == "Strawberry Arena"
        owner.post("/admin/lag/aik", data=form | {"pattern": "hoops"})
        assert "stripe" not in content.current.facts["aik"]["shirt"]  # How wide the stripes were

    def test_save_without_changing_anything(self, owner):
        """What a browser sends then is what the page shows, also for the parts that the shirt does not have"""
        for team in content.get_entries("teams", PLAYED_SEASON):
            page = f"/admin/lag/{team['team_id']}"
            assert "Inget var ändrat." in text(owner.post(page, data=form_on(owner.get(page))))
        assert "facts" not in content.current.settings

    def test_take_away_a_word(self, owner):
        """The back of the shirt gets the ordinary short name, and the town is not shown"""
        assert content.FACTS["fc-stockholm"]["town"]
        page = "/admin/lag/fc-stockholm"
        owner.post(page, data=form_on(owner.get(page)) | {"short_name": "Internazionale"})
        assert self.shirt_of(owner, "fc-stockholm")["short_name"] == "Internazionale"
        owner.post(page, data=form_on(owner.get(page)) | {"short_name": "", "town": " "})
        team = self.shirt_of(owner, "fc-stockholm")
        assert (team["short_name"], team["town"]) == ("Stockholm", None)

    def test_another_way_to_write_a_name(self, owner):
        page = "/admin/lag/fc-stockholm"
        for spelling, answer in (("", "Skriv namnet så som det står i källan."),
                                 ("AIK", "AIK är ett eget lag i tabellen"),
                                 ("FC Stockholm", "är namnet som tabellerna har redan"),
                                 ("FC Stockholm Internazionale", "räknas som FC Stockholm.")):
            assert answer in text(owner.post(f"{page}/namn", data={"spelling": spelling}))
        assert "FC Stockholm Internazionale En annan stavning Ta bort" in text(owner.get(page))
        results = {"teams": [{"team_name": "FC Stockholm Internazionale"}],
                   "scorers": [{"team_name": "AIK/FC Stockholm Internazionale"}]}
        assert automation.correct(results) == {"teams": [{"team_name": "FC Stockholm"}],
                                               "scorers": [{"team_name": "AIK/FC Stockholm"}]}
        owner.post(f"{page}/namn/ta-bort", data={"spelling": "FC Stockholm Internazionale"})
        assert automation.correct(results) == results

    def test_find_a_team(self, owner):
        """By its name or its town. The page of the team opens at once if there is only one."""
        assert owner.get("/admin/lag?q=hacken").url.path == "/admin/lag/bk-hacken"
        assert owner.get("/admin/lag?q=Hällevik").url.path == "/admin/lag/mjallby-aif"
        several = text(owner.get("/admin/lag?q=ifk"))
        assert "IFK Göteborg" in several and "BK Häcken" not in several
        assert "Inget lag heter eller har hetat så." in text(owner.get("/admin/lag?q=zzz"))

    def test_the_lists(self, owner):
        everybody = len(content.get_entries("teams", NEW_SEASON))
        assert text(owner.get("/admin/lag?visa=alla")).endswith(f"Visa alla {everybody}")
        assert owner.get("/admin/lag?visa=alla&hela=1").text.count('class="row"') == everybody


# --- The clubs behind the teams ---

class TestClubs:
    """The teams are the ones on the site today: IF Sylvia is gone, and nobody has said why. See test_clubs.py too."""
    QUESTION = "Vart tog IF Sylvia vägen?"

    @pytest.fixture
    def panel(self, owner):
        content.current.results.pop(NEW_SEASON)
        content.current.__post_init__()
        return owner

    @pytest.fixture
    def answer(self, panel):
        """What somebody answers about IF Sylvia, and what the panel says then"""
        def send(**form):
            response = panel.post("/admin/godkann/lag/if-sylvia", data=form)
            return response.url.path, text(response)
        return send

    @pytest.fixture
    def save(self, panel):
        """Something on the page of a team"""
        def send(address, **form):
            response = panel.post(f"/admin/lag/{address}", data=form)
            return response.url.path.removeprefix("/admin/lag/"), text(response)
        return send

    def names(self, client, team_id):
        """What visitors see: the name and what is on the back, the latest season first"""
        history = client.get(f"/api/teams/{team_id}").json()["history"]
        teams = [client.get(f"/api/teams/{team_id}?season={year['season']}").json()["team"] for year in history if year["rank"]]
        return [(team["team_name"], team["short_name"]) for team in teams]

    def test_the_question(self, panel):
        for page in ("/admin", "/admin/godkann", "/admin/lag/if-sylvia"):
            shown = panel.get(page)
            assert self.QUESTION in text(shown) and 'href="/admin/godkann/lag/if-sylvia">Svara' in shown.text
        gone = "Frågan är redan besvarad, eller ersatt av en nyare."
        assert gone in text(panel.post("/admin/godkann", data={"key": "borta if-sylvia", "answer": "yes"}))
        page = text(panel.get("/admin/godkann/lag/if-sylvia"))
        assert f"Kom trea i division 2 Södra Svealand 2025. Finns inte i tabellerna för {PLAYED_SEASON}." in page
        near = [page.index(name) for name in ("Lindö FF Division 2 Södra Svealand, 5 km bort", "Karlslunds IF", "Fittja IF")]
        assert near == sorted(near) and "Säsongen" not in page
        assert gone in text(panel.get("/admin/godkann/lag/aik"))
        assert panel.get("/admin/godkann/lag/x").status_code == 404

    def test_it_has_gone_into_another_club(self, panel, answer, call, db):
        """And somebody can say that it was wrong"""
        call(db["users"].insert_one, {"_id": "anna@example.com", "followed_teams": ["if-sylvia"]})
        assert answer(what="ihop", other="lindo-ff", followers="true")[0] == "/admin/godkann"
        page = text(panel.get("/admin/godkann?visa=klara"))
        assert f"Klara 1 {self.QUESTION} Gick ihop med Lindö FF. Olga Ägare, i dag 05.30 Gått ihop Ångra" in page
        assert "IF Sylvia har gått ihop med Lindö FF" in text(panel.get("/admin/logg"))
        assert self.QUESTION not in text(panel.get("/admin/godkann"))
        assert "Lindö FF Gick ihop inför 2026" in text(panel.get("/admin/lag/if-sylvia"))
        assert "IF Sylvia Gick in i klubben inför 2026" in text(panel.get("/admin/lag/lindo-ff"))
        assert "Gick ihop med Lindö FF inför 2026" in text(panel.get("/admin/lag?visa=borta"))
        assert panel.get("/api/seasons").json()["moved"]["if-sylvia"] == "lindo-ff"

        undo = form_on(panel.get("/admin/godkann?visa=klara"))
        response = panel.post("/admin/godkann/angra", data=undo)
        assert "Ångrat. Frågan om IF Sylvia väntar igen." in text(response) and "Ångra svaret" not in text(response)
        assert self.QUESTION in text(panel.get("/admin/godkann"))
        assert "if-sylvia" not in panel.get("/api/seasons").json()["moved"]
        assert call(db["users"].find_one, {"_id": "anna@example.com"})["followed_teams"] == ["if-sylvia"]  # All the time
        assert f"Svaret på frågan ”{self.QUESTION}” är ångrat" in text(panel.get("/admin/logg"))
        assert "Det går inte att ångra längre." in text(panel.post("/admin/godkann/angra", data=undo))

    def test_what_comes_with_it(self, panel, answer):
        """Only what somebody has chosen"""
        assert "Klart. IF Sylvia har gått ihop med Lindö FF." in answer(what="ihop", other="lindo-ff", years="true")[1]
        assert "if-sylvia" not in panel.get("/api/seasons").json()["moved"]
        assert "IF Sylvia" in [year.get("name") for year in panel.get("/api/teams/lindo-ff").json()["history"]]

    def test_it_has_a_new_name(self, panel, answer):
        """Written by hand, as when there is no JavaScript. What is chosen above does not count then."""
        where, said = answer(what="namn", other="fittja-if", another=" lindö  ff ")
        assert (where, "Klart. IF Sylvia heter Lindö FF från 2026." in said) == ("/admin/godkann", True)
        assert "Heter Lindö FF. Olga Ägare, i dag 05.30 Bytt namn Ångra" in text(panel.get("/admin/godkann?visa=klara"))
        page = panel.get("/admin/lag/if-sylvia")
        assert page.url.path == "/admin/lag/lindo-ff"
        assert ("Lindö FF Från och med 2026. På ryggen: Lindö Används nu IF Sylvia Till och med 2025. På ryggen: Sylvia Ändra"
                in text(page))
        assert self.names(panel, "lindo-ff") == [("Lindö FF", "Lindö"), ("IF Sylvia", "Sylvia")]

    def test_it_plays_somewhere_else(self, panel, answer):
        assert "Klart. Sidan för IF Sylvia ligger kvar." in answer(what="borta")[1]
        assert "Olga Ägare, i dag 05.30 Spelar inte Ångra" in text(panel.get("/admin/godkann?visa=klara"))
        assert "IF Sylvia spelar inte i de här serierna 2026" in text(panel.get("/admin/logg"))
        assert self.QUESTION not in text(panel.get("/admin/godkann"))

        # Later somebody finds out more. Then there is no question, and it can have happened in another year.
        page = panel.get("/admin/godkann/lag/if-sylvia?vad=ihop&lag=ik-sleipner")
        assert "Säsongen 2026 Säsongen 2027" in text(page) and form_on(page)["other"] == "ik-sleipner"
        where, said = answer(what="ihop", other="ik-sleipner", season="2027")
        assert (where, "Klart." in said) == ("/admin/lag/if-sylvia", True)
        assert "IK Sleipner Gick ihop inför 2027" in said
        assert "Det går inte att ångra längre." not in text(panel.get("/admin/godkann?visa=klara"))

    @pytest.mark.parametrize("form, problem", [
        ({}, "Välj vad som har hänt med laget."), ({"what": "x", "other": "lindo-ff"}, "Välj vad som har hänt med laget."),
        ({"what": "namn"}, "Välj vilket lag det är."), ({"what": "ihop", "other": "if-sylvia"}, "Välj vilket lag det är."),
        ({"what": "namn", "another": "zzz"}, "Inget lag heter eller har hetat så."),
        ({"what": "ihop", "another": "umeå"}, "Skriv hela namnet."),
        ({"what": "namn", "other": "aik"}, "IF Sylvia och AIK finns båda i tabellen för 2025, så de är två lag."),
        ({"what": "namn", "another": "team tg"}, "IF Sylvia och Umeå FF finns båda i tabellen för 2025, så de är två lag."),
    ])
    def test_an_answer_that_is_not_right(self, panel, answer, call, db, form, problem):
        where, said = answer(**form)
        assert (where, problem in said) == ("/admin/godkann/lag/if-sylvia", True)
        assert call(db["approvals"].count_documents, {}) == 0
        assert set(register.KNOWN) == set(content.current.register.links)

    def test_a_question_with_the_new_name(self, panel):
        """They are from the same town. A yes is enough, and a no leads to the other answers."""
        page = "/admin/lag/lindo-ff"
        panel.post(page, data=form_on(panel.get(page)) | {"town": "Norrköping"})
        title = "Heter IF Sylvia numera Lindö FF?"
        start, questions = panel.get("/admin"), panel.get("/admin/godkann")
        assert f"{title} Laget är nytt 2026 och kommer från samma ort. Ja, samma lag Nej, något annat" in text(start)
        assert "Lindö FF är nytt 2026 och kommer också från Norrköping." in text(questions)
        assert 'href="/admin/godkann/lag/if-sylvia">Nej, något annat' in questions.text
        assert title in text(panel.get(page)) and title in text(panel.get("/admin/lag/if-sylvia"))
        page = text(panel.get("/admin/godkann/lag/if-sylvia"))
        assert "Lindö FF Division 2 Södra Svealand, samma ort Karlslunds IF Division 2 Södra Svealand, 94 km bort" in page

        form = {"key": "namn if-sylvia", "back": "/admin"}
        panel.post("/admin/godkann", data=form | {"answer": "no"})  # Somebody without the link. There is more to say then.
        assert title in text(panel.get("/admin/godkann"))
        response = panel.post("/admin/godkann", data=form | {"answer": "yes"})
        assert (response.url.path, "Klart. IF Sylvia heter Lindö FF från 2026." in text(response)) == ("/admin", True)
        assert f"{title} Olga Ägare, i dag 05.30 Ja Ångra" in text(panel.get("/admin/godkann?visa=klara"))
        panel.post("/admin/godkann/angra", data=form_on(panel.get("/admin/godkann?visa=klara")))
        assert title in text(panel.get("/admin/godkann"))

    def test_a_second_team(self, panel):
        """That answer can be undone too"""
        form = {"key": "andralag umea-fc-akademi", "answer": "yes"}
        assert "Umeå FC Akademi räknas som andralag till Umeå FC." in text(panel.post("/admin/godkann", data=form))
        assert "Umeå FC Akademi Andralag" in text(panel.get("/admin/lag/umea-fc"))
        assert "Umeå FC Det här är andralaget" in text(panel.get("/admin/lag/umea-fc-akademi"))
        panel.post("/admin/godkann/angra", data=form_on(panel.get("/admin/godkann?visa=klara")))
        assert "Är Umeå FC Akademi andralaget till Umeå FC?" in text(panel.get("/admin/godkann"))
        assert "second_team_of" not in content.current.facts["umea-fc-akademi"]

    def test_a_name_from_next_season(self, panel, save):
        where, said = save("aik/nytt-namn", new_name=" AIK  Solna ", new_short_name="Solna", season="2027")
        assert (where, "Klart. AIK heter AIK Solna från 2027." in said) == ("aik-solna", True)
        assert ("AIK Solna Från och med 2027. På ryggen: Solna Börjar gälla 2027 AIK Till och med 2026. På ryggen: AIK Används nu"
                in said)
        assert self.names(panel, "aik") == [("AIK", "AIK"), ("AIK", "AIK")]
        assert "/lag/aik-solna Används nu /lag/aik Skickas vidare" in said
        assert "AIK heter AIK Solna från 2027" in text(panel.get("/admin/logg"))
        assert "Inget var ändrat." in text(panel.post("/admin/lag/aik", data=form_on(panel.get("/admin/lag/aik"))))

    def test_a_name_from_this_season(self, panel, save):
        assert save("aik/nytt-namn", new_name="AIK Solna", season="2026")[0] == "aik-solna"
        assert self.names(panel, "aik") == [("AIK Solna", "Solna"), ("AIK", "AIK")]

    @pytest.mark.parametrize("team_id, name, season, problem", [
        ("aik", " ", "2027", "Skriv det nya namnet."), ("aik", "AIK/Solna", "2027", "Skriv det nya namnet."),
        ("aik", "Aik", "2027", "Aik är bara en annan stavning."),
        ("aik", "AIK Solna", "2025", "Välj från vilken säsong"), ("aik", "AIK Solna", "", "Välj från vilken säsong"),
        ("umea-ff", "Umeå", "2026", "Välj från vilken säsong"),  # It has had this one since then
        ("aik", "Gais", "2027", "AIK och Gais finns båda i tabellen för 2026, så de är två lag."),
        ("if-sylvia", "Team TG", "2026", "finns båda i tabellen för 2025"),
        ("karlslunds-if", "Ariana FC", "2027", "finns båda i tabellen för 2026"),
        ("if-sylvia", "Umeå FF", "2027", "finns båda i tabellen för 2025"),
    ])
    def test_a_new_name_that_is_not_right(self, save, team_id, name, season, problem):
        where, said = save(f"{team_id}/nytt-namn", new_name=name, season=season)
        assert (where, problem in said, set(content.current.register.links)) == (team_id, True, set(register.KNOWN)), said

    def test_somebody_has_said_something_else_already(self, answer, save):
        answer(what="borta")
        assert "Du har redan sagt vad som hände med laget inför 2026." in save("if-sylvia/nytt-namn", new_name="Sylvia", season="2026")[1]

    def test_the_old_name(self, panel, save):
        """What it was, and when it ended"""
        path, form = "umea-ff/gammalt-namn", {"link": "team-tg-2026", "old_name": "Team TG", "old_short_name": "Team TG", "until": "2025"}
        for wrong, problem in (({"link": "aik-2026"}, "Namnet är redan borttaget."), ({"old_name": " "}, "Skriv vad laget hette."),
                               ({"until": "1999"}, "Välj den sista säsongen med det gamla namnet."), ({}, "Inget var ändrat.")):
            assert problem in save(path, **form | wrong)[1]
        assert "Klart. Umeå FF hette Team TG FF till och med 2025." in save(path, **form | {"old_name": "Team TG FF", "old_short_name": "TG"})[1]
        assert self.names(panel, "umea-ff") == [("Umeå FF", "Umeå FF"), ("Team TG FF", "TG")]
        save(path, **form | {"until": "2026"})
        assert self.names(panel, "umea-ff") == [("Team TG", "Team TG"), ("Team TG", "Team TG")]
        assert content.current.club_id("umea-ff") == "c00153"

    def test_it_was_never_the_same_club(self, panel, save):
        """Also when the site has known it from the beginning. Then there is something to ask about."""
        where, said = save("umea-ff/gammalt-namn/ta-bort", link="team-tg-2026")
        assert (where, "Klart. Team TG och Umeå FF är två olika lag." in said) == ("umea-ff", True)
        assert "Vart tog Team TG vägen?" in text(panel.get("/admin/godkann"))
        assert panel.get("/api/teams/team-tg").json()["team"]["team_name"] == "Team TG"
        assert "Namnet är redan borttaget." in save("umea-ff/gammalt-namn/ta-bort", link="team-tg-2026")[1]
        form = {"what": "namn", "other": "umea-ff"}
        assert "Klart. Team TG heter Umeå FF från 2026." in text(panel.post("/admin/godkann/lag/team-tg", data=form))
        assert self.names(panel, "umea-ff") == [("Umeå FF", "Umeå FF"), ("Team TG", "Team TG")]

    def test_a_new_name_that_was_wrong(self, save):
        """It has not been in any table yet, so there is only one team left"""
        save("aik/nytt-namn", new_name="AIK Solna", season="2027")
        where, said = save("aik-solna/gammalt-namn/ta-bort", link="aik-2027")
        assert (where, "Klart. Laget heter AIK." in said, set(content.current.register.links)) == ("aik", True, set(register.KNOWN))

    def test_find_it_by_a_name_that_begins_next_season(self, panel, answer, save):
        save("aik/nytt-namn", new_name="Solna Fotboll", season="2027")
        assert panel.get("/admin/lag?q=solna+fotboll").url.path == "/admin/lag/solna-fotboll"
        found = panel.get("/api/search-teams?q=solna fotboll").json()["results"]
        assert [(team["team_name"], "former" in team) for team in found] == [("AIK", False)]
        assert "IF Sylvia har gått ihop med Solna Fotboll." in answer(what="ihop", another="Solna Fotboll")[1]

    def test_what_belongs_to_a_name_that_was_wrong(self, panel, answer, save):
        """It belongs to the club, and not to the name"""
        save("aik/nytt-namn", new_name="Solna Fotboll", season="2027")
        answer(what="ihop", other="solna-fotboll", followers="true")
        save("solna-fotboll/hor-ihop", other="gais", how="second")
        save("solna-fotboll/gammalt-namn/ta-bort", link="aik-2027")
        assert "Gick ihop med AIK inför 2026" in text(panel.get("/admin/lag?visa=borta"))
        assert "Andralag till AIK" in text(panel.get("/admin/lag?visa=alla&hela=true"))
        assert panel.get("/api/seasons").json()["moved"]["if-sylvia"] == "aik"

    def test_what_belongs_to_a_spelling(self, panel, answer, save):
        """Lindö FF turns out to be another way to write a team from last year"""
        answer(what="ihop", other="lindo-ff", followers="true")
        save("lindo-ff/hor-ihop", other="gais", how="second")
        gone = next(team["team_id"] for team in content.get_entries("teams", PLAYED_SEASON - 1)
                    if team["team_id"] not in content.current.seasons[PLAYED_SEASON]["ids"].values() and team["team_id"] != "if-sylvia")
        save(f"{gone}/namn", spelling="Lindö FF")
        assert panel.get("/api/seasons").json()["moved"]["if-sylvia"] == gone
        assert content.current.facts["gais"]["second_team_of"] == gone
        assert panel.get("/admin/lag?visa=borta").status_code == 200

    def test_a_second_team_with_a_new_name(self, panel, save):
        save("aik/hor-ihop", other="gais", how="second")
        save("gais/nytt-namn", new_name="AIK Ungdom", season="2027")
        paths = re.findall(r'name="path" value="(.*?)"', panel.get("/admin/lag/aik").text)
        assert paths == ["facts.aik-ungdom.second_team_of"]
        assert "hör inte längre ihop" in save("aik/hor-ihop/ta-bort", path=paths[0])[1]
        assert 'name="path"' not in panel.get("/admin/lag/aik").text

    def test_it_can_only_go_into_one_club(self, panel, answer, save):
        answer(what="ihop", other="lindo-ff")
        problem = "IF Sylvia har redan gått ihop med Lindö FF, inför 2026. Ta bort det först."
        assert problem in answer(what="ihop", other="ifk-norrkoping", season="2027")[1]
        assert problem in save("if-sylvia/nytt-namn", new_name="Sylvia", season="2027")[1]
        assert "IF Sylvia Gick in i klubben inför 2026" in text(panel.get("/admin/lag/lindo-ff"))

    def test_put_two_teams_together(self, panel, save):
        assert "Klart. Gais är andralag till AIK." in save("aik/hor-ihop", other="gais", how="second")[1]
        assert content.is_same_club({"team_id": "aik"}, {"team_id": "gais"})
        assert "AIK är andralag till Gais. Ta bort det först." not in save("aik/hor-ihop", other="gais", how="second")[1]
        assert "Gais är andralag till AIK. Ta bort det först." in save("aik/hor-ihop", other="gais", how="first")[1]
        path = re.search(r'name="path" value="(.*?)"', panel.get("/admin/lag/aik").text)[1]
        assert "Klart. AIK och Gais hör inte längre ihop." in save("aik/hor-ihop/ta-bort", path=path)[1]
        assert "Det är redan borttaget." in save("aik/hor-ihop/ta-bort", path=path)[1]
        assert "Klart. AIK är andralag till Gais." in save("aik/hor-ihop", other="gais", how="first")[1]
        for form in ({"other": "aik", "how": "second"}, {"other": "x", "how": "second"}):
            assert "Välj det andra laget." in save("aik/hor-ihop", **form)[1]
        assert "Välj hur lagen hör ihop." in save("aik/hor-ihop", other="gais", how="x")[1]

    @pytest.mark.parametrize("one, other", [("if-sylvia", "lindo-ff"), ("lindo-ff", "if-sylvia")])
    def test_two_clubs_that_have_become_one(self, panel, one, other):
        """It does not matter on which page somebody says so. There is more to choose on the next one."""
        response = panel.post(f"/admin/lag/{one}/hor-ihop", data={"other": other, "how": "merged"})
        assert str(response.url).endswith("/admin/godkann/lag/if-sylvia?vad=ihop&lag=lindo-ff")
        form = form_on(response)
        assert (form["what"], form["other"], form["followers"], "years" in form) == ("ihop", "lindo-ff", "true", False)
        panel.post("/admin/godkann/lag/if-sylvia", data=form)
        path = re.search(r'name="path" value="(.*?)"', panel.get(f"/admin/lag/{one}").text)[1]
        assert "hör inte längre ihop" in text(panel.post(f"/admin/lag/{one}/hor-ihop/ta-bort", data={"path": path}))
        assert self.QUESTION in text(panel.get("/admin/godkann"))

    def test_two_teams_that_both_play(self, save):
        said = save("aik/hor-ihop", other="gais", how="merged")[1]
        assert "AIK och Gais finns båda i tabellerna för 2026, så de är två lag." in said

    def test_a_spelling_that_is_another_club(self, answer, save):
        answer(what="ihop", other="lindo-ff")
        save("orebro-sk/namn", spelling="ÖSK")
        for spelling, problem in (("Team TG", "Team TG är ett namn som Umeå FF har haft."),
                                  ("Umeå FF", "Umeå FF är ett eget lag i tabellen för 2026."),
                                  ("IF Sylvia", "IF Sylvia är ett eget lag i tabellen för 2025."),
                                  ("ÖSK", "ÖSK räknas redan som Örebro SK. Ta bort det där först.")):
            assert problem in save("aik/namn", spelling=spelling)[1]
        assert "IF Sylvia är en egen klubb, som gick ihop med Lindö FF." in save("lindo-ff/namn", spelling="IF Sylvia")[1]
        assert "Team TG är ett namn som laget har haft. Det känns igen ändå." in save("umea-ff/namn", spelling="Team TG")[1]

    def test_the_lists(self, panel):
        page = text(panel.get("/admin/lag?visa=bytt"))
        assert "Spelade 2026 148 Borta 2026 16 Har bytt namn 3 Nya 2026 16" in page
        assert "Umeå FF Hette Team TG till och med 2025" in page
        assert "IF Sylvia Division 2 Södra Svealand 2025" in text(panel.get("/admin/lag?visa=borta"))
        assert "Lindö FF" in text(panel.get("/admin/lag?visa=nya"))
        assert "Umeå FF" not in text(panel.get("/admin/lag?visa=nya"))

    def test_find_it_by_an_old_name(self, panel):
        for address in ("/admin/lag?q=team+tg", "/admin/lag?q=TEAM+TG", "/admin/lag/team-tg"):
            assert panel.get(address).url.path == "/admin/lag/umea-ff"
        assert panel.get("/admin/lag?q=sylvia").url.path == "/admin/lag/if-sylvia"
        assert panel.get("/admin/lag/x").status_code == 404

    def test_how_the_teams_were_recognised(self, panel, call, db):
        assert "148 av 148 lag är igenkända" in text(panel.get("/admin/kallor"))
        assert "148 samma namn" in text(panel.get("/admin/kallor/lag")) or "samma namn 148" in text(panel.get("/admin/kallor/lag"))
        call(automation.remember_names, db, {"AIK Fotboll": "AIK", "Sylvia IF": "IF Sylvia"})
        page = text(panel.get("/admin/kallor/lag"))
        assert "samma namn 147 samma siffror 1 okända 0" in page and "AIK I källan: AIK Fotboll" in page
        assert "AIK Fotboll Kändes igen på siffrorna Ta bort" in text(panel.get("/admin/lag/aik"))
        assert "AIK Fotboll räknas som AIK, som hade samma siffror" in text(panel.get("/admin/logg"))


# --- Results that somebody writes ---

class TestResults:
    FORM = {"home": "aik", "away": "gais", "home_goals": "2", "away_goals": "1", "day": f"{NEW_SEASON}-04-09"}

    def read(self, client, team_id):
        content._checked_at = 0.0
        team = client.get(f"/api/teams/{team_id}?season={NEW_SEASON}").json()["team"]
        return team["points"], team["goals_for"], team["goals_against"]

    def test_a_match_that_no_source_has(self, owner, call, db):
        assert "AIK mot Gais, 2–1, är sparat." in text(owner.post("/admin/kallor/resultat", data=self.FORM))
        assert (self.read(owner, "aik"), self.read(owner, "gais")) == ((3, 2, 1), (0, 1, 2))
        what = "AIK mot Gais den 9 april, 2–1, är inskrivet för hand"
        assert what in text(owner.get(f"/admin/tabeller/{NEW_SEASON}")) and what in text(owner.get("/admin/logg"))

        owner.post("/admin/kallor/resultat", data=self.FORM | {"home": "gais", "away": "aik", "home_goals": "0",
                                                                "away_goals": "0"})
        assert (self.read(owner, "aik"), self.read(owner, "gais")) == ((4, 2, 1), (1, 1, 2))
        version = call(db["season_versions"].find({}).sort("replaced_at", 1).to_list)[0]
        owner.post(f"/admin/tabeller/{NEW_SEASON}/tillbaka/{version['_id']}")
        assert self.read(owner, "aik") == (0, 0, 0)

    @pytest.mark.parametrize("wrong, problem", [
        ({"away": "aik"}, "Välj två olika lag."), ({"home": "x"}, "Välj två olika lag."),
        ({"away": "helsingborgs-if"}, "AIK och Helsingborgs IF spelar inte i samma serie."),
        ({"home_goals": ""}, "Fyll i hur många mål lagen gjorde"),
        ({"away_goals": "31"}, "Fyll i hur många mål lagen gjorde"),
        ({"day": ""}, "Välj vilken dag matchen spelades."), ({"day": f"{NEW_SEASON}-04-11"}, "senast i dag"),
        ({"day": f"{PLAYED_SEASON}-04-09"}, f"Matchen måste vara spelad {NEW_SEASON}"),
    ])
    def test_problems(self, owner, call, db, wrong, problem):
        assert problem in text(owner.post("/admin/kallor/resultat", data=self.FORM | wrong))
        assert call(db["seasons"].count_documents, {}) == 0


    def test_a_season_that_is_locked(self, owner, call, db):
        """There is no form, and a form that somebody had open already does nothing"""
        call(db["seasons"].insert_one, {**content.current.results[NEW_SEASON], "_id": NEW_SEASON, "is_locked": True})
        call(content.content_changed, db)
        page = owner.get("/admin/kallor")
        assert f"Säsongen {NEW_SEASON} är låst, så inga fler resultat går att lägga till." in text(page)
        assert 'action="/admin/kallor/resultat"' not in page.text and f"Du själv {NEW_SEASON} är låst" in text(page)
        assert "Lås upp den under Tabeller först." in text(owner.post("/admin/kallor/resultat", data=self.FORM))
        assert self.read(owner, "aik") == (0, 0, 0)


# --- The seasons ---

class TestSeasons:
    PAGE = "/admin/tabeller"

    @pytest.fixture
    def finish(self, call, db, clock, monkeypatch):
        """The day after the last round of the new season. The numbers are the ones from the year before."""
        norrland = season_change.CALENDAR[NEW_SEASON]["Division 2 Norrland"] | {"matches": 22}
        monkeypatch.setitem(season_change.CALENDAR[NEW_SEASON], "Division 2 Norrland", norrland)
        clock.move_to(datetime(NEW_SEASON, 11, 28, 4, 30, tzinfo=timezone.utc))
        results = automation.only_results(content.current.results[PLAYED_SEASON]) | {"season": NEW_SEASON}
        call(automation.publish_season, db, results, "Automatiken", "Ett test.")
        call(season_change.end_seasons, db)

    def test_before_the_first_match(self, owner, no_source):
        page = owner.get(self.PAGE)
        said = text(page)
        assert f"Säsongen {NEW_SEASON} Börjar om 42 dagar Sajten visar slutställningen för {PLAYED_SEASON}. " in said
        assert f"Den byter till {NEW_SEASON} av sig själv när det första resultatet har kommit." in said
        assert "Allsvenskan 22–23 maj Sista omgången 27 november" in said and "Datum saknas" not in said
        assert "Källan till resultaten saknas." in said and 'href="/admin/kallor">Välj källa' in page.text
        assert f"{PLAYED_SEASON} Slutställning 148 lag. Låst med sina vikter." in said
        assert f"{NEW_SEASON} Inte börjat 148 lag. Visas på sajten när den första matchen är spelad." in said

    @pytest.mark.parametrize("day, status", [
        (21, "Börjar i morgon"), (22, "Börjar nu"), (23, "Börjar nu"), (24, "Borde ha börjat")])
    def test_the_countdown(self, log_in, clock, day, status):
        clock.move_to(datetime(NEW_SEASON, 5, day, 10, 0, tzinfo=timezone.utc))
        owner = log_in(OWNER, "Olga Ägare", "owner")
        assert f"Säsongen {NEW_SEASON} {status} " in text(owner.get(self.PAGE))

    def test_the_dates(self, owner, monkeypatch):
        """Division 2 has one row until somebody asks for all of its series"""
        here, source = f"{self.PAGE}/{NEW_SEASON}/datum", "https://example.com/omgangar"
        monkeypatch.setitem(season_change.CALENDAR, NEW_SEASON, {
            "Allsvenskan": {"first": f"{NEW_SEASON}-04-03", "last": f"{NEW_SEASON}-11-28", "source": source},
            "Ettan Norra": {"first": f"{NEW_SEASON}-04-03", "source": source}})
        said = text(owner.get(self.PAGE))
        assert "Allsvenskan 3–4 april Sista omgången 28 november Superettan Inget datum Ettan 3–4 april" in said
        assert "Ettan Södra saknar datum Division 2 Inget datum" in said
        assert "Datum saknas för Superettan, Ettan Södra och division 2." in said

        page = owner.get(here)
        form = form_on(page)
        assert len(form) == 2 * (1 + 1 + 2 + 1) and form["first-Allsvenskan"] == f"{NEW_SEASON}-04-03"
        assert page.text.count(f'href="{source}"') == 2 and "Division 2, alla sex serier" in text(page)
        for wrong, problem in (({"first-Superettan": f"{PLAYED_SEASON}-04-03"}, f"Dagarna måste vara under {NEW_SEASON}."),
                               ({"first-Superettan": "i april"}, f"Dagarna måste vara under {NEW_SEASON}."),
                               ({"last-Division 2": f"{NEW_SEASON}-04-01", "first-Division 2": f"{NEW_SEASON}-04-17"},
                                "Den sista omgången i division 2 Norra Götaland kan inte vara före den första.")):
            response = owner.post(here, data=form | wrong)
            assert f"{problem} Inget är ändrat." in text(response) and response.url.path == here
        assert "Inget var ändrat." in text(owner.post(here, data=form))

        days = {"first-Division 2": f"{NEW_SEASON}-04-17", "last-Division 2": f"{NEW_SEASON}-10-09",
                "first-Allsvenskan": f"{NEW_SEASON}0404"}  # An old browser lets people write what they want
        said = text(owner.post(here, data=form | days))
        assert "Datumen är sparade." in said and "Division 2 17–18 april Sista omgången 9 oktober" in said
        assert "Allsvenskan 4 april" in said and "Datum saknas för Superettan och Ettan Södra." in said
        assert owner.get(here).text.count(f'href="{source}"') == 1  # It says something else about Allsvenskan
        assert f"Datumen för säsongen {NEW_SEASON} är ändrade" in text(owner.get("/admin/logg"))

        form = form_on(owner.get(f"{here}?hela=true"))
        assert len(form) == 2 * 10 and form["first-Division 2 Norrland"] == f"{NEW_SEASON}-04-17"
        owner.post(here, data=form | {"first-Division 2 Norrland": f"{NEW_SEASON}-04-24"})
        assert season_change.dates_of(NEW_SEASON, "Division 2 Norrland")["first"] == f"{NEW_SEASON}-04-24"
        assert len(form_on(owner.get(here))) == 2 * 10  # They are not the same any more

    def test_the_change(self, owner, play, call, db, api_client):
        """Somebody holds it back, lets it go and regrets it"""
        def shown():
            content._checked_at = 0.0
            return api_client.get("/api/seasons").json()["default_season"]

        assert f"Sajten visar {PLAYED_SEASON} tills du säger något annat." in text(owner.post(f"{self.PAGE}/byt/av"))
        page = owner.get(self.PAGE)
        assert f"Den byter inte till {NEW_SEASON} förrän du säger till." in text(page)
        assert "Slå på om sajten ska byta av sig själv." in text(page)
        assert f'action="{self.PAGE}/byt/pa"' in page.text
        assert "Nu byter sajten säsong av sig själv." in text(owner.post(f"{self.PAGE}/byt/pa"))
        owner.post(f"{self.PAGE}/byt/av")

        owner.post("/admin/kallor/resultat", data=TestResults.FORM)
        assert shown() == PLAYED_SEASON
        said = text(owner.get(self.PAGE))
        assert f"Säsongen {NEW_SEASON} Visas inte Säsongen {NEW_SEASON} har börjat, men sajten visar {PLAYED_SEASON}." in said
        assert "2 av 148 lag har fått sitt nummer." in said and "Byt säsong automatiskt." not in said
        assert f"Sajten visar {NEW_SEASON} nu." in text(owner.post(f"{self.PAGE}/{NEW_SEASON}/visa"))
        assert shown() == NEW_SEASON

        said = text(owner.get(self.PAGE))
        assert f"Säsongen {NEW_SEASON} I gång Sajten bytte till {NEW_SEASON} i dag kl. 05.30. 2 av 148 lag har fått " in said
        assert "Allsvenskan 2 av 16 har fått sitt nummer Superettan 0 av 16 Börjar 22–23 maj" in said
        assert f"Visa {PLAYED_SEASON} igen" in said and f"{NEW_SEASON} 148 lag i fyra serier" in said
        owner.post(f"{self.PAGE}/{PLAYED_SEASON}/visa")
        assert shown() == PLAYED_SEASON and "Sajten bytte till" not in text(owner.get(self.PAGE))
        assert owner.post(f"{self.PAGE}/{PLAYED_SEASON - 1}/visa").status_code == 400

    def test_when_everybody_has_begun(self, owner, log_in, play, clock):
        for team in content.get_entries("teams", NEW_SEASON):
            play(team["team_id"])
        said = text(owner.get(self.PAGE))
        assert "Alla 148 lag har fått sitt nummer. 74 av 2" in said.replace("\N{NO-BREAK SPACE}", " ")
        assert "Allsvenskans sista omgång är den 27 november." in said and "Allsvenskan 8 av 240 matcher spelade" in said
        assert "Lås nu" not in said and "igen" not in said
        assert "pågår. Den kan låsas när den är slut." in text(owner.post(f"{self.PAGE}/{NEW_SEASON}/las/pa"))
        assert "is_locked" not in content.current.results[NEW_SEASON]
        clock.move_to(datetime(NEW_SEASON, 12, 4, 4, 30, tzinfo=timezone.utc))
        said = text(log_in(OWNER, "Olga Ägare", "owner").get(self.PAGE))
        assert "Matcher saknas" in said and "Allsvenskans sista omgång var den 27 november." in said and "Lås nu" in said
        owner.post(f"{self.PAGE}/{NEW_SEASON}/las/pa")
        assert content.current.is_locked(NEW_SEASON)

    def test_when_it_is_over(self, finish, owner, todos):
        said = text(owner.get(self.PAGE))
        assert f"Säsongen {NEW_SEASON} Låses den 11 december Alla matcher är spelade." in said
        assert "Allsvenskan Klar 240 matcher spelade" in said
        assert f"{NEW_SEASON} Slutställning 148 lag. Inte låst." in said
        page = text(owner.post(f"{self.PAGE}/{NEW_SEASON}/las/av"))
        assert f"Säsongen {NEW_SEASON} låses inte förrän du säger till." in page and "Lås säsongen" in page
        assert (f"{self.PAGE}/{NEW_SEASON}", f"Säsongen {NEW_SEASON} är inte låst", "Tabeller") in todos()
        said = text(owner.get(self.PAGE))
        assert f"Säsongen {NEW_SEASON} Inte låst Säsongen är slut, men den låses inte av sig själv." in said
        assert "Lås nu" in said and "Vänta med att låsa" not in said
        assert f"Säsongen {NEW_SEASON} är låst." in text(owner.post(f"{self.PAGE}/{NEW_SEASON}/las/pa"))
        assert "Tabeller" not in [area for _, _, area in todos()]
        assert f"Säsongen {NEW_SEASON + 1} Inget datum" in text(owner.get(self.PAGE))

    def test_a_question_comes_first(self, finish, owner, call, db):
        results = automation.only_results(content.current.results[NEW_SEASON])
        call(automation.ask, db, {**results, "teams": results["teams"][1:]}, ["Borta ur tabellen: Mjällby AIF"])
        said = text(owner.get(self.PAGE))
        assert f"Säsongen {NEW_SEASON} Väntar på ditt svar" in said and "Lås nu" not in said
        response = owner.post(f"{self.PAGE}/{NEW_SEASON}/las/pa")
        assert response.url.path == "/admin/godkann" and "Svara på frågan om tabellerna först." in text(response)
        assert not content.current.is_locked(NEW_SEASON)

    def test_an_older_version(self, finish, owner, call, db):
        """Nobody can go back to it in a season that is locked"""
        results = automation.only_results(content.current.results[NEW_SEASON])
        call(automation.publish_season, db, {**results, "teams": results["teams"][1:]}, "Automatiken", "Ett test.")
        here, version = f"{self.PAGE}/{NEW_SEASON}", call(db["season_versions"].find({}).sort("replaced_at", -1).to_list)[0]
        assert "Gå tillbaka" in text(owner.get(here))
        owner.post(f"{here}/las/pa")
        said = text(owner.get(here))
        assert "Gå tillbaka" not in said and "Lås upp säsongen om du vill gå tillbaka till en av dem." in said
        assert "Vikterna är Allsvenskan 3,0, Superettan 2,5, Ettan 2,0 och division 2 1,6." in said
        response = owner.post(f"{here}/tillbaka/{version['_id']}")
        assert response.status_code == 409 and "Lås upp den under Tabeller" in text(response)
        assert "är upplåst. Lås den igen när du är klar." in text(owner.post(f"{here}/las/av"))
        assert "Den äldre versionen visas nu." in text(owner.post(f"{here}/tillbaka/{version['_id']}"))
        assert len(content.get_entries("teams", NEW_SEASON)) == 148


# --- Control the automations ---

class TestAutomations:

    def test_change_the_schedule(self, owner, tick):
        tick()
        page = "/admin/automationer/tabeller"
        owner.post(page, data={"on": "true", "wait_for_yes": "true", "often": "day-6", "at": "21:15"})
        assert "Nästa gång i morgon 21.15" in text(owner.get("/admin"))  # It is a Saturday
        assert "Varje söndag kl. 21.15" in text(owner.get("/admin/automationer"))
        assert form_on(owner.get(page)) == {"on": "true", "wait_for_yes": "true", "often": "day-6", "at": "21:15"}
        log = text(owner.get("/admin/logg"))
        assert "Tabeller och skytteliga är på, varje söndag kl. 21.15, frågar alltid först" in log
        assert "tabeller" not in tick(days=1)
        assert "tabeller" in tick(hours=16)

    @pytest.mark.parametrize("form", [
        {"often": "day", "at": "25:00"}, {"often": "day"}, {"often": "0"}, {"often": "x"},
    ])
    def test_a_schedule_that_does_not_exist(self, owner, call, db, form):
        owner.post("/admin/automationer/tabeller", data={"on": "true"} | form)
        assert call(db["automations"].find_one, {"_id": "tabeller"}) is None

    def test_turn_it_off_and_on(self, owner, tick):
        """The schedule is the same after that"""
        tick()
        page = "/admin/automationer/stadning"
        owner.post(page, data={"on": "true", "often": "day", "at": "06:20"})
        assert "Städning är av." in text(owner.post(f"{page}/av"))
        assert "stadning" not in tick(hours=1)
        assert "Städning är på." in text(owner.post(f"{page}/pa"))
        assert form_on(owner.get(page))["at"] == "06:20"
        assert "Nästa gång i morgon 06.20" in text(owner.get("/admin"))
        assert owner.post(f"{page}/x").status_code == 404

    def test_run_now(self, owner, call, db):
        """The history says who did it"""
        shown = text(owner.post("/admin/automationer/stadning/kor"))
        assert shown.startswith("Det fanns inget att ta bort.")
        assert "Startad av Olga Ägare" in shown
        call(db["automations"].update_one, {"_id": "stadning"},
             {"$set": {"running_until": database.now_utc() + timedelta(minutes=5)}})
        assert "Den kör redan." in text(owner.post("/admin/automationer/stadning/kor"))

    def test_who_has_changed_something(self, owner, tick):
        """The automations write there too"""
        owner.post("/admin/automationer/nyheter/av")
        play = {"home": "aik", "away": "gais", "home_goals": "1", "away_goals": "0", "day": f"{NEW_SEASON}-04-09"}
        owner.post("/admin/kallor/resultat", data=play)
        everything, people, automations = (
            text(owner.get(f"/admin/logg{visa}")) for visa in ("", "?visa=personer", "?visa=automatiken"))
        for shown, is_there in ((everything, True), (people, True), (automations, False)):
            assert ("Nyheter är av" in shown) == ("AIK mot Gais" in shown) == is_there


# --- Posts for Instagram and X ---

class TestPosts:
    """What the automation does with them is in test_posts.py"""

    @pytest.fixture
    def studio(self, fake_buffer, known, owner):
        """Instagram and X are connected"""
        return owner

    @pytest.fixture
    def posts(self, call, db):
        return lambda **query: call(db["social_posts"].find(query).sort("send_at", 1).to_list)

    def make(self, client, team_id="aik", template="veckans-troja", **changes):
        """A new post, with what is on the page and the changes"""
        page = client.get(f"/admin/inlagg/nytt?mall={template}&vem={team_id}")
        return client.post("/admin/inlagg/nytt", data=form_on(page) | {"action": "save"} | changes)

    def test_before_anything_is_connected(self, owner, tick, posts):
        """It is possible to look and to prepare, and the picture can be saved and sent by hand"""
        tick()
        page = owner.get("/admin/inlagg")
        assert "Inget skickas förrän Instagram eller X är kopplat." in text(page) and "/admin/kallor#konton" in page.text
        assert "Veckans tröja: " in text(page) and "Bäst " in text(page)
        shown = owner.get(f"/admin/inlagg/{posts()[0]['_id']}")
        assert "Inget skickas förrän Instagram eller X är kopplat." in text(shown)
        assert "Inte kopplat" in text(shown) and "Ladda ner bilden" in text(shown) and "Skicka nu" not in text(shown)
        assert "Inlägget är sparat." in text(self.make(owner))
        post, = posts(by="Olga Ägare")
        assert (post["value"], post["channels"], post["text"]) == ("aik", ["instagram", "x"], None)
        self.make(owner, text="a" * 900)  # It does not fit on X, and that can be connected before it is sent
        assert posts(text="a" * 900)[0]["channels"] == ["instagram"]
        assert "Inte kopplat än" in text(owner.get("/admin/kallor"))

    def test_make_a_post(self, studio, posts):
        """What is on the page is what is sent"""
        page = studio.get(f"/admin/inlagg/nytt?dag={NEW_SEASON}-04-14&mall=veckans-troja&vem=gais&format=story")
        form = form_on(page)
        assert "Veckans tröja: Gais" in form["text"] and form["at"] == f"{NEW_SEASON}-04-14T07:00"
        assert (form["instagram"], form["x"], "story" in form) == ("true", "true", False)
        assert 'class="post-picture in-story"' in page.text
        form |= {"action": "save", "text": "Kolla in Gais!\r\n\r\nSnyggt.", "at": f"{NEW_SEASON}-04-14T18:30",
                 "story": "true"}
        response = studio.post("/admin/inlagg/nytt", data=form)
        assert (response.url.path, "Inlägget är sparat." in text(response)) == ("/admin/inlagg", True)
        assert "Veckans tröja: Gais 14 apr 18.30 Planerat" in text(response)
        post, = posts(by="Olga Ägare")
        assert (post["text"], post["channels"], post["approved_by"]) == (
            "Kolla in Gais!\n\nSnyggt.", ["instagram", "story", "x"], "Olga Ägare")
        assert "Inlägget är redan sparat eller skickat." in text(studio.post("/admin/inlagg/nytt", data=form))  # Two clicks
        assert len(posts(by="Olga Ägare")) == 1

        page = studio.get(f"/admin/inlagg/{post['_id']}")
        assert "Skickas 14 apr 18.30. Du lade till det själv." in text(page)
        assert form_on(page)["text"] == "Kolla in Gais!\n\nSnyggt."
        form = form_on(page) | {"action": "save", "text": "Gais!"}
        assert "Inlägget är sparat." in text(studio.post(page.url.path, data=form))
        assert posts(by="Olga Ägare")[0]["text"] == "Gais!"
        assert "Inlägget Veckans tröja: Gais är sparat" in text(studio.get("/admin/logg"))

    def test_another_team_without_javascript(self, studio, posts):
        """The page still has the picture and the text of the first one, so it is shown again"""
        page = studio.get("/admin/inlagg/nytt?vem=gais")
        response = studio.post("/admin/inlagg/nytt", data=form_on(page) | {"action": "save", "vem": "aik"})
        assert response.status_code == 400
        assert "Bilden och texten är nya. Läs igenom dem och spara igen." in text(response)
        assert "Veckans tröja: AIK" in form_on(response)["text"] and posts(by="Olga Ägare") == []
        studio.post("/admin/inlagg/nytt", data=form_on(response) | {"action": "save"})
        assert posts(by="Olga Ägare")[0]["value"] == "aik"
        response = self.make(studio, mall="topp-fem")
        assert "De fem bästa lagen av 148:" in form_on(response)["text"] and response.status_code == 400

    def test_save_it_twice(self, studio, posts):
        """Nothing is new the second time, but it is still saved"""
        self.make(studio)
        page = f"/admin/inlagg/{posts(by='Olga Ägare')[0]['_id']}"
        for _ in range(2):
            assert "Inlägget är sparat." in text(studio.post(page, data=form_on(studio.get(page)) | {"action": "save"}))

    @pytest.mark.parametrize("is_new", [True, False])
    @pytest.mark.parametrize("written", [None, "Heja AIK!"])
    def test_the_table_changes_while_somebody_reads(self, studio, posts, call, db, is_new, written):
        """The page says 14:e and the picture would say 9:e. So it is shown again, with what they have written."""
        page = studio.get("/admin/inlagg/nytt?vem=aik")
        if not is_new:
            self.make(studio)
            page = studio.get(f"/admin/inlagg/{posts(by='Olga Ägare')[0]['_id']}")
        form = form_on(page) | {"action": "save"} | ({"text": written} if written else {})
        assert "AIK, 14:e" in form["text"] or written
        play_as(call, db, "AIK", wins=16)
        response = studio.post(page.url.path, data=form)
        assert response.status_code == 400
        assert "Tabellen har ändrats. Läs igenom inlägget och spara igen." in text(response)
        assert form_on(response)["text"] == (written or social.make(social.TEMPLATES["veckans-troja"], "aik").text)
        assert [post["text"] for post in posts(by="Olga Ägare")] == ([] if is_new else [None])
        assert "Inlägget är sparat." in text(studio.post(page.url.path, data=form_on(response) | {"action": "save"}))
        assert [post["text"] for post in posts(by="Olga Ägare")] == [written]

    @pytest.mark.parametrize("changes, problem", [
        ({"text": "a" * 281}, "Texten är 1 tecken för lång för X."),
        ({"text": "a" * 2201, "x": ""}, "Texten är för lång. Den får ha högst 2 200 tecken."),
        ({"text": " \n"}, "Skriv en text."),
        ({"instagram": "", "x": ""}, "Välj minst ett ställe där inlägget ska synas."),
        ({"at": f"{NEW_SEASON}-04-10T05:29"}, "Välj en tid som inte har varit."),
        ({"at": "i morgon"}, "Välj en tid som inte har varit."),
    ])
    def test_problems(self, studio, posts, changes, problem):
        """What somebody has written is still there"""
        response = self.make(studio, **{"text": "Hej!"} | changes)
        assert (response.status_code, problem in text(response)) == (400, True)
        assert form_on(response)["text"].strip() == changes.get("text", "Hej!").strip()
        assert posts(by="Olga Ägare") == []

    def test_a_long_text_for_instagram(self, studio, posts):
        """X is not chosen, so it does not matter how much fits there"""
        assert "Inlägget är sparat." in text(self.make(studio, text="a" * 2200, x=""))

    def test_send_now(self, studio, fake_buffer, posts, tick):
        response = self.make(studio, action="now")
        assert "Inlägget skickas nu." in text(response) and "Instagram Skickas X Skickas" in text(response)
        assert len(fake_buffer.posts) == 2
        tick(minutes=10)
        page = studio.get(response.url.path)
        assert "Skickat i dag 05.30." in text(page) and "https://example.com/post-2" in page.text
        assert "Gör ett liknande" in text(page) and "<textarea" not in page.text
        assert "Veckans tröja: AIK I dag 05.30" in text(studio.get("/admin/inlagg?visa=skickade"))
        for action in "save", "now":
            assert "Inlägget är redan skickat eller överhoppat." in text(
                studio.post(response.url.path, data={**form_on(studio.get("/admin/inlagg/nytt?vem=aik")), "action": action}))
        assert "Inlägget är redan skickat eller överhoppat." in text(studio.post(f"{response.url.path}/hoppa-over"))
        assert len(fake_buffer.posts) == 2

    def test_it_is_sent_while_somebody_writes(self, studio, posts, tick):
        """What they have written is not lost"""
        self.make(studio)
        page = f"/admin/inlagg/{posts(by='Olga Ägare')[0]['_id']}"
        form = form_on(studio.get(page)) | {"action": "save"}
        tick(days=3)
        assert "Inlägget är redan skickat eller överhoppat." in text(studio.post(page, data=form))
        response = studio.post(page, data=form | {"text": "Min nya text"})
        assert response.status_code == 400
        assert "eller överhoppat. Din text finns kvar här, om du vill göra ett nytt." in text(response)
        assert form_on(response)["text"] == "Min nya text" and 'action="/admin/inlagg/nytt"' in response.text
        new = form_on(response) | {"action": "save", "at": f"{NEW_SEASON}-04-20T12:00"}
        assert "Inlägget är sparat." in text(studio.post("/admin/inlagg/nytt", data=new))
        assert [post["text"] for post in posts(by="Olga Ägare")] == [None, "Min nya text"]

    @pytest.mark.parametrize("is_skipped", [True, False])
    def test_it_stops_halfway(self, studio, fake_buffer, posts, tick, call, db, is_skipped):
        """Instagram has got it, but not X"""
        async def stop():
            await db["settings"].update_one({"_id": "site"}, {"$set": {"paused": True}}, upsert=True)
        fake_buffer.problems["createPost"] = stop
        page = self.make(studio, action="now")
        assert "Inlägget skickas om en stund." in text(page) and "Instagram Skickas X Väntar" in text(page)
        assert "Automatiken är stoppad. När den är på igen skickas inlägget till X." in text(page)
        assert "Veckans tröja: AIK I dag 05.30 Stoppat" in text(studio.get("/admin/inlagg"))
        fake_buffer.problems = {}
        if is_skipped:
            assert "Skicka inte till X" in text(page)
            page = studio.post(f"{page.url.path}/hoppa-over")
            assert "Inlägget skickas inte till X." in text(page) and "X Skickades inte" in text(page)
            assert "Skicka inte till" not in text(page) and "Automatiken är stoppad." not in text(page)
        studio.post("/admin/nodstopp", data={"stop": "false"})
        for _ in range(2):
            tick(minutes=10)
        assert [post["channelId"] for post in fake_buffer.posts] == (["ig"] if is_skipped else ["ig", "x"])
        assert posts(by="Olga Ägare")[0]["status"] == "sent"

    def test_send_now_when_everything_is_stopped(self, studio, fake_buffer, posts):
        studio.post("/admin/nodstopp", data={"stop": "true"})
        assert "Skicka nu" not in text(studio.get("/admin/inlagg/nytt"))
        response = self.make(studio, action="now")
        assert "Inget kan skickas just nu." in text(response)
        assert fake_buffer.posts == posts(by="Olga Ägare") == []

    @pytest.mark.parametrize("answer, said, status", [
        ("yes", "Inlägget skickas i morgon kl. 07.00.", "Planerat"), ("no", "Inlägget hoppas över.", "Hoppas över"),
    ])
    def test_a_question(self, studio, todos, posts, tick, answer, said, status):
        """It comes two days before the post"""
        post, *_ = posts()
        assert todos() == []
        tick(days=1)
        (address, title, area), = todos()
        key = unquote(address).removeprefix("/admin/godkann#")
        assert (key.split()[0], title, area) == (
            post["_id"], f"Inlägget ”{post['content']['name']}” väntar på ditt ja", "Godkänn")
        for page in "/admin/godkann", f"/admin/inlagg/{post['_id']}":
            shown = text(studio.get(page))
            assert "Ja, skicka" in shown and post["content"]["text"].split("\n")[0] in shown
        hint = "Skickas till Instagram och X i morgon kl. 07.00. Du frågas före varje inlägg."
        assert hint in text(studio.get("/admin/godkann"))
        assert said in text(studio.post("/admin/godkann", data={"key": key, "answer": answer}))
        assert todos() == []
        assert f"{post['content']['name']} I morgon 07.00 {status}" in text(studio.get("/admin/inlagg"))
        assert "Frågan är redan besvarad" in text(studio.post("/admin/godkann", data={"key": key, "answer": "yes"}))
        assert f"Ska inlägget ”{post['content']['name']}” skickas?" in text(studio.get("/admin/godkann?visa=klara"))

    @pytest.mark.parametrize("change", ["the table", "the time", "the text"])
    def test_an_old_question(self, studio, fake_buffer, todos, posts, tick, call, db, change):
        """The yes was about something else, so it gets a new question"""
        play_as(call, db, "Trelleborgs FF", wins=22)
        tick(minutes=10)
        post, = posts(template="raketen")
        call(db["social_posts"].delete_many, {"_id": {"$ne": post["_id"]}})
        tick(days=3)

        def questions():
            return [unquote(address).partition("#")[2] for address, title, _ in todos() if title.startswith("Inlägget")]
        key, = questions()
        if change == "the table":
            play_as(call, db, "Umeå FF", wins=24, draws=2, losses=0)
            assert "Raketen: Umeå FF" in text(studio.get("/admin/godkann"))
        else:
            changes = {"send_at": post["send_at"] + timedelta(hours=1)} if change == "the time" else {
                "text": "En annan text", "text_for": post["content"]["text"]}
            call(db["social_posts"].update_one, {"_id": post["_id"]}, {"$set": changes})
        answer = studio.post("/admin/godkann", data={"key": key, "answer": "yes"})
        assert "Frågan är redan besvarad, eller ersatt av en nyare." in text(answer)
        assert posts(template="raketen")[0]["approved_by"] is None
        assert len(questions()) == 1 and key not in questions()

    def test_say_yes_on_the_page_of_the_post(self, studio, todos, posts, tick):
        """With a change at the same time"""
        tick(days=1)
        path = f"/admin/inlagg/{posts()[0]['_id']}"
        form = form_on(studio.get(path)) | {"text": "Min egen text", "x": ""}
        assert "Inlägget skickas i morgon kl. 07.00." in text(studio.post(path, data=form | {"action": "yes"}))
        assert (posts()[0]["text"], posts()[0]["channels"], todos()) == ("Min egen text", ["instagram"], [])
        assert "Inlägget hoppas över." in text(studio.post(f"{path}/hoppa-over"))
        assert "Inlägget är redan skickat eller överhoppat." in text(studio.post(f"{path}/hoppa-over"))  # Two clicks
        assert "Skickas inte. Olga Ägare sa nej." in text(studio.get(path))

    def test_new_numbers_after_somebody_wrote_a_text(self, studio, todos, posts, call, db):
        self.make(studio, text="AIK har elva vinster!")
        post, = posts(by="Olga Ägare")
        studio.post("/admin/automationer/inlagg", data={"on": "true", "often": "10"})  # It does not ask any more
        assert todos() == []
        play_as(call, db, "AIK", wins=12)
        assert [title for _, title, _ in todos()] == ["Inlägget ”Veckans tröja: AIK” väntar på ditt ja"]
        assert "Du frågas för att tabellen har ändrats sedan texten skrevs." in text(studio.get("/admin/godkann"))
        page = studio.get(f"/admin/inlagg/{post['_id']}")
        assert "Tabellen har ändrats sedan texten skrevs, så läs den en gång till." in text(page)
        studio.post(page.url.path, data=form_on(page) | {"action": "yes", "text": "AIK har tolv vinster!"})
        assert todos() == []

    def test_a_new_table_waits_for_an_answer(self, studio, todos, posts, tick, call, db):
        """The numbers can be old, so no post is sent on its own"""
        studio.post("/admin/automationer/inlagg", data={"on": "true", "often": "10"})  # It does not ask any more
        tick(days=1)
        assert todos() == []
        call(automation.ask, db, automation.only_results(content.current.results[PLAYED_SEASON]), ["Ett lag är borta."])
        post, *_ = posts()
        assert f"Inlägget ”{post['content']['name']}” väntar på ditt ja" in [title for _, title, _ in todos()]
        for page in "/admin/godkann", f"/admin/inlagg/{post['_id']}":
            assert "En ny tabell väntar på ditt svar, så siffrorna kan vara gamla." in text(studio.get(page))

    @pytest.mark.parametrize("answer, said", [
        ("yes", "Inlägget skickas igen så snart som möjligt."), ("no", "Inlägget skickas inte igen."),
    ])
    def test_a_post_that_did_not_come_out(self, studio, fake_buffer, todos, posts, tick, answer, said):
        fake_buffer.problems["createPost"] = httpx.Response(200, json={
            "data": {"createPost": {"__typename": "LimitReachedError", "message": "No room"}}})
        response = self.make(studio, action="now", x="")
        assert "Inlägget kom inte ut." in text(response)
        post, = posts(by="Olga Ägare")
        (address, title, area), = todos()
        assert (title, area) == ("Inlägget ”Veckans tröja: AIK” kom inte ut på Instagram", "Godkänn")
        for page in "/admin/godkann", f"/admin/inlagg/{post['_id']}":
            assert "No room" in text(studio.get(page)) and "Ja, skicka igen" in text(studio.get(page))
        fake_buffer.problems = {}
        form = {"key": unquote(address).removeprefix("/admin/godkann#"), "answer": answer}
        assert said in text(studio.post("/admin/godkann", data=form))
        tick(minutes=10)
        tick(minutes=10)
        assert len(fake_buffer.posts) == (answer == "yes")
        assert posts(by="Olga Ägare")[0]["status"] == ("sent" if answer == "yes" else "skipped")

    def test_it_did_not_come_out_the_second_time_either(self, studio, fake_buffer, todos, tick):
        """A page that has been open since the first time asks about something else"""
        def key():
            (address, _, _), = todos()
            return unquote(address).removeprefix("/admin/godkann#")
        fake_buffer.problems["createPost"] = httpx.Response(200, json={
            "data": {"createPost": {"__typename": "LimitReachedError", "message": "No room"}}})
        self.make(studio, action="now", x="")
        old = {"key": key(), "answer": "yes"}
        studio.post("/admin/godkann", data=old)
        tick(minutes=10)
        assert key() != old["key"]
        assert "Frågan är redan besvarad, eller ersatt av en nyare." in text(studio.post("/admin/godkann", data=old))
        fake_buffer.problems = {}
        tick(minutes=10)
        assert fake_buffer.posts == []

    def test_the_rules(self, log_in, fake_buffer, tick, posts):
        """An editor can choose them too"""
        editor = log_in(EDITOR, "Edda", "editor")
        content.current.results.pop(NEW_SEASON)
        tick()
        page = editor.get("/admin/inlagg?visa=mallar")
        for template in social.TEMPLATES.values():
            assert f"{template.name} {template.when}. {template.time}." in text(page)
        assert "Just nu frågar automatiken före varje inlägg" in text(page)
        assert "Sparat." in text(editor.post("/admin/inlagg/mallar/veckans-troja", data={"rule": "off"}))
        assert {post["template"] for post in posts(status="planned")} == {"bast-i-lanet"}
        skipped, = posts(status="skipped")
        assert re.search("Veckans tröja: .*? Hoppas över", text(editor.get("/admin/inlagg")))
        assert "Skickas inte. Mallen är avstängd." in text(editor.get(f"/admin/inlagg/{skipped['_id']}"))
        assert "Inget är skickat än." in text(editor.get("/admin/inlagg?visa=skickade"))
        page = editor.get("/admin/inlagg?visa=mallar")
        assert re.search(r'Regel för Veckans tröja.*?<option value="off" selected>', page.text)
        assert "Mallen Veckans tröja: av" in text(editor.get("/admin/logg"))
        for path, rule in ("veckans-troja", "x"), ("x", "off"):
            assert editor.post(f"/admin/inlagg/mallar/{path}", data={"rule": rule}).status_code == 404

    def test_the_automation(self, studio, todos):
        """It asks before every post until somebody says that it does not have to"""
        page = "/admin/automationer/inlagg"
        assert form_on(studio.get(page)) == {"on": "true", "wait_for_yes": "true", "often": "10", "at": ""} | {
            "at": form_on(studio.get(page))["at"]}
        assert "Fråga mig före varje inlägg" in text(studio.get(page))
        studio.post(page, data={"on": "true", "often": "10"})
        assert todos() == []
        assert "Just nu frågar automatiken" not in text(studio.get("/admin/inlagg?visa=mallar"))
        shown = text(studio.get(page))
        assert "Varje timme" in shown and "Varje dag" not in shown  # Every post has a time of its own
        assert studio.post(page, data={"on": "true", "often": "day", "at": "12:00"}).status_code == 400
        assert "Varje dag" in text(studio.get("/admin/automationer/tabeller"))

    def test_somebody_said_yes_but_it_was_not_sent(self, studio, posts, tick, call, db):
        """It is in the list of what has been sent, so that they can see why"""
        self.make(studio, team_id="ik-sirius", template="ny-etta")
        play_as(call, db, "Hammarby IF", wins=30)
        tick(hours=3)
        post, = posts(by="Olga Ägare")
        assert "Ny etta: IK Sirius I dag 08.00 Skickades inte" in text(studio.get("/admin/inlagg?visa=skickade"))
        assert "Skickas inte. Stämmer inte längre." in text(studio.get(f"/admin/inlagg/{post['_id']}"))
        other, *_ = posts(status="planned")
        studio.post(f"/admin/inlagg/{other['_id']}/hoppa-over")  # A no is not one of them
        assert other["content"]["name"] not in text(studio.get("/admin/inlagg?visa=skickade"))

    def test_choose_the_accounts(self, owner, known, new_buffer, todos):
        """There can be more than one, so only a person knows which is ours"""
        new_buffer.organizations["organization"].append(new_buffer.x | {"id": "x2", "serviceId": "other", "name": "privat"})
        page = text(owner.get("/admin/kallor"))
        assert "Kontrollera igen" in page and "Så kopplar du dem" in page
        assert "Kontona är kontrollerade." in text(owner.post("/admin/kallor/konton/kontrollera"))
        assert todos() == [("/admin/kallor#konton", "Välj konto för Instagram och X", "Källor")]
        page = owner.get("/admin/kallor")
        assert "Instagram Välj konto X Välj konto" in text(page) and "Så kopplar du dem" not in text(page)
        assert form_on(page) == {"instagram": "on-instagram", "x": ""}
        assert "Inget skickas förrän Instagram eller X är kopplat." in text(owner.get("/admin/inlagg"))
        response = owner.post("/admin/kallor/konton", data=form_on(page))
        assert "Inläggen skickas till Instagram (fotbollsliv)." in text(response)
        assert todos() == [("/admin/kallor#konton", "Välj konto för X", "Källor")]
        response = owner.post("/admin/kallor/konton", data=form_on(response) | {"x": "on-x"})
        assert "Inläggen skickas till Instagram (fotbollsliv) och X (fotbollsliv_se)." in text(response)
        assert "Instagram fotbollsliv Kopplat X fotbollsliv_se Kopplat" in text(response) and todos() == []
        assert form_on(response) == {"instagram": "on-instagram", "x": "on-x"}
        response = owner.post("/admin/kallor/konton", data={"instagram": "inget", "x": "nobody"})
        assert "Inget konto är valt, så inget skickas." in text(response) and text(response).count("Används inte") == 2
        assert form_on(response) == {"instagram": "inget", "x": "inget"}
        assert todos() == []

    def test_an_editor_cannot_choose_the_accounts(self, log_in, new_buffer):
        editor = log_in(EDITOR, "Edda", "editor")
        assert "Kontona är kontrollerade." in text(editor.post("/admin/kallor/konton/kontrollera"))
        page = editor.get("/admin/kallor")
        assert "Instagram Välj konto" in text(page) and form_on(page) == {} and "Bara ägaren kan välja konton." in text(page)
        assert editor.post("/admin/kallor/konton", data={"x": "on-x"}).status_code == 403

    def test_something_is_wrong_with_the_accounts(self, studio, fake_buffer, todos, tick, posts):
        post, *_ = posts()
        fake_buffer.x["isDisconnected"] = True
        studio.post("/admin/kallor/konton/kontrollera")
        assert todos() == [("/admin/kallor#konton", "X fungerar inte", "Källor")]
        page = text(studio.get("/admin/kallor"))
        assert "X fotbollsliv_se. Buffer har tappat kontakten med kontot. Logga in på nytt hos Buffer. Fungerar inte" in page
        shown = text(studio.get("/admin/inlagg/nytt"))
        assert "X Fungerar inte just nu" in shown and "Instagram Bild i flödet" in shown
        assert "Inget skickas" not in text(studio.get("/admin/inlagg"))
        fake_buffer.problems["account"] = httpx.Response(401, text="No")
        answer = studio.post("/admin/kallor/konton/kontrollera")
        assert text(answer).count("Buffer godkänner inte nyckeln.") == 2 and "Så kopplar du dem" in text(answer)
        assert ("/admin/kallor#konton", "Buffer fungerar inte", "Källor") in todos()
        tick(days=1)
        assert "Inget skickas förrän kontona fungerar igen. Se vad som är fel" in text(studio.get("/admin/inlagg"))
        page = f"/admin/inlagg/{post['_id']}"  # It can still be changed and skipped
        assert "Inget skickas förrän kontot fungerar igen." in text(studio.get(page))
        assert "Inlägget är sparat." in text(studio.post(page, data=form_on(studio.get(page)) | {"action": "save"}))
        assert "Inlägget hoppas över." in text(studio.post(f"{page}/hoppa-over"))

    def test_the_week_on_the_start_page(self, studio, posts):
        self.make(studio, at=f"{NEW_SEASON}-04-11T20:15")
        page = studio.get("/admin")
        week = text(page).partition("Veckans inlägg")[2]
        assert "Veckans tröja: AIK Kl. 20.15" in week
        days = re.findall(r'href="/admin/inlagg/nytt\?dag=(.*?)"', page.text)
        assert days == [f"{NEW_SEASON}-04-10"]  # The rest of the week

    def test_the_picture(self, studio, posts):
        """Also of a post that nobody but the panel has seen"""
        post, *_ = posts()
        address, = {*re.findall(rf'src="(/admin/inlagg/{post["_id"]}/small.jpg\?v=\w+)"', studio.get("/admin/inlagg").text)}
        response = studio.get(address)
        assert (response.headers["content-type"], "private" in response.headers["cache-control"]) == ("image/jpeg", True)
        for path in f"{post['_id']}/huge.jpg", "nobody", "nobody/small.jpg":
            assert studio.get(f"/admin/inlagg/{path}").status_code == 404


# --- The content ---

class TestBlog:
    POST = {"title": "Inför <b>2027</b>", "excerpt": "En mening.", "text": "Ett.\r\n\r\nTvå.", "category": "Analys",
            "published_at": "", "action": "publish"}

    def shown(self, client):
        content._checked_at = 0.0
        return client.get("/api/blog").json()["posts"]

    def test_publish_change_and_remove(self, owner):
        response = owner.post("/admin/blogg/nytt", data=self.POST)
        assert "<b>2027" not in response.text  # A title is a text, not a part of the page
        post, = self.shown(owner)
        assert post == {
            "id": post["id"], "title": "Inför <b>2027</b>", "excerpt": "En mening.", "content": "Ett.\n\nTvå.",
            "category": "Analys", "published_at": "2027-04-10T05:30:00+02:00", "teams": [],
        }
        page = f"/admin/blogg/{post['id']}"
        assert 'value="2027-04-10T05:30"' in owner.get(page).text
        owner.post(page, data=self.POST | {"title": "Nytt", "published_at": "2027-04-01T00:10"})
        assert [(p["id"], p["title"], p["published_at"][:10]) for p in self.shown(owner)] == [
            (post["id"], "Nytt", "2027-04-01")]
        owner.post(f"{page}/ta-bort")
        assert self.shown(owner) == []

    def test_the_teams_in_a_post(self, owner):
        """In the order that they are mentioned, with what it takes to show their shirts"""
        post = {"excerpt": "Hammarby före AIK.", "text": "AIK mot Bajen.\n\nGais."}
        owner.post("/admin/blogg/nytt", data=self.POST | post)
        assert self.shown(owner)[0]["teams"] == ["hammarby-if", "aik", "gais"]
        teams = owner.get("/api/blog").json()["teams"]
        gais, = (team for team in content.get_entries("teams", content.default_season()) if team["team_id"] == "gais")
        assert teams["gais"] == content.brief(gais)

    def test_a_link_to_a_post(self, owner):
        """What Facebook and others show. A title is a text there too."""
        owner.post("/admin/blogg/nytt", data=self.POST | {"text": "AIK mot Gais."})
        post, = self.shown(owner)
        page = owner.get(f"/blogg/{post['id']}").text
        assert '<meta property="og:title" content="Inför &lt;b&gt;2027&lt;/b&gt;">' in page and "<b>" not in page
        assert '<meta property="og:image" content="http://testserver/api/share/aik.jpg">' in page
        assert owner.get("/blogg/finns-inte").status_code == 404

    def test_drafts_and_schedules(self, owner, clock):
        draft = {"title": "Utkast", "action": "draft", "excerpt": "", "text": ""}
        owner.post("/admin/blogg/nytt", data=self.POST | draft)
        owner.post("/admin/blogg/nytt", data=self.POST | {"title": "Senare", "published_at": "2027-04-10T12:00"})
        assert self.shown(owner) == []
        assert "Kommer i dag 12.00" in text(owner.get("/admin/blogg")) and "Utkast" in text(owner.get("/admin/blogg"))
        clock.shift(timedelta(hours=7))
        assert [post["title"] for post in self.shown(owner)] == ["Senare"]

        # A draft gets its date when it is published, not when it was written
        clock.shift(timedelta(days=3))
        page = "/admin/blogg/" + re.search(r'/admin/blogg/(utkast-\w+)', owner.get("/admin/blogg").text)[1]
        owner.post(page, data=form_on(owner.get(page)) | {"excerpt": "En mening.", "text": "Ett.", "action": "publish"})
        assert [(post["title"], post["published_at"][:10]) for post in self.shown(owner)] == [
            ("Utkast", "2027-04-13"), ("Senare", "2027-04-10")]

    @pytest.mark.parametrize("change, answer", [
        ({"action": "draft"}, "Texten ”Inför 2027” är sparad som utkast."), ({}, "Texten ”Inför 2027” är publicerad."),
        ({"published_at": "2027-04-11T09:00"}, "Texten ”Inför 2027” publiceras i morgon 09.00."),
    ])
    def test_what_the_panel_answers(self, owner, change, answer):
        assert answer in text(owner.post("/admin/blogg/nytt", data=self.POST | {"title": "Inför 2027"} | change))
        assert answer.rstrip(".") in text(owner.get("/admin/logg"))

    def test_the_picture_of_a_post(self, owner):
        """The shirt of the team that is chosen, or of the first one in the text"""
        form = self.POST | {"text": "AIK mot Gais.", "team": "gais"}
        owner.post("/admin/blogg/nytt", data=form)
        post, = self.shown(owner)
        assert post["teams"][0] == "gais"
        page = f"/admin/blogg/{post['id']}"
        assert form_on(owner.get(page))["team"] == "gais"
        owner.post(page, data=form_on(owner.get(page)) | {"team": "", "action": "publish"})
        assert self.shown(owner)[0]["teams"] == ["aik", "gais"]

    def test_something_is_missing(self, owner):
        """What was written is still there"""
        response = owner.post("/admin/blogg/nytt", data=self.POST | {"excerpt": ""})
        assert (response.status_code, "Fyll i rubrik, ingress och text" in text(response)) == (400, True)
        assert "Ett.\n\nTvå." in response.text
        assert self.shown(owner) == []


class TestAds:
    AD = {"name": "Annonsör", "link_url": "https://example.com/", "on": "true", "starts_on": "", "ends_on": ""}

    def save(self, owner, page="ny", image=PNG, **fields):
        files = {"image": ("bild.png", image)} if image else None
        return owner.post(f"/admin/annonser/{page}", data=self.AD | fields, files=files)

    def shown(self, client):
        content._checked_at = 0.0
        return client.get("/api/ads").json()["ads"]

    def test_add_change_and_remove(self, owner, call, db):
        assert "Annonsen Annonsör är sparad." in text(self.save(owner))
        ad, = self.shown(owner)
        assert ad["link_url"] == "https://example.com/"
        picture = owner.get(ad["image_url"])
        assert (picture.content, picture.headers["content-type"]) == (PNG, "image/png")
        assert picture.headers["cache-control"] == "public, max-age=31536000, immutable"

        self.save(owner, ad["id"], image=None, link_url="https://example.com/ny")  # The picture stays
        assert self.shown(owner) == [ad | {"link_url": "https://example.com/ny"}]
        self.save(owner, ad["id"], image=b"\xff\xd8\xff" + b"0" * 50)
        assert owner.get(ad["image_url"]).status_code == 404
        assert owner.get(self.shown(owner)[0]["image_url"]).headers["content-type"] == "image/jpeg"

        owner.post(f"/admin/annonser/{ad['id']}/ta-bort")
        assert self.shown(owner) == []
        assert call(db["images"].count_documents, {}) == 0

    def test_dates(self, owner, clock):
        self.save(owner, starts_on="2027-04-11", ends_on="2027-04-12")
        assert "Börjar 11 april" in text(owner.get("/admin/annonser"))
        seen = []
        for _ in range(4):
            seen.append(len(self.shown(owner)))
            clock.shift(timedelta(days=1))
        assert seen == [0, 1, 1, 0]
        assert "Slut" in text(owner.get("/admin/annonser"))

    @pytest.mark.parametrize("fields, problem", [
        ({"name": " "}, "Fyll i vem som annonserar"),
        ({"link_url": "javascript:alert(1)"}, "Länken måste börja med https://"),
        ({"link_url": "http://example.com"}, "Länken måste börja med https://"),
        ({"link_url": "https://[example.com"}, "Länken måste börja med https://"),
        ({"image": None}, "Välj en bild"),
        ({"image": b"<svg onload='alert(1)'></svg>"}, "formatet PNG, JPG, GIF eller WebP"),
        ({"image": PNG + b"0" * admin_content.IMAGE_MAX_BYTES}, "Bilden är för stor"),
        ({"starts_on": "2027-05-02", "ends_on": "2027-05-01"}, "Den sista dagen är före den första"),
    ])
    def test_problems(self, owner, call, db, fields, problem):
        response = self.save(owner, **fields)
        assert (response.status_code, problem in text(response)) == (400, True)
        assert self.shown(owner) == []
        assert call(db["images"].count_documents, {}) == 0


    def test_turn_it_off_and_on(self, owner):
        self.save(owner)
        page = f"/admin/annonser/{self.shown(owner)[0]['id']}"
        assert "Annonsen Annonsör är avstängd." in text(owner.post(f"{page}/av"))
        assert self.shown(owner) == [] and "Avstängd" in text(owner.get("/admin/annonser"))
        owner.post(f"{page}/pa")
        assert len(self.shown(owner)) == 1


class TestNews:

    def shown(self, client):
        content._checked_at = 0.0
        return [item["source"] for item in client.get("/api/news").json()["items"]]

    def test_hide_an_article(self, owner):
        owner.post("/admin/automationer/nyheter/kor")
        article = {"article_id": "https://example.com/?p=11"}
        assert self.shown(owner) == ["Bollsvenskan", "SVT Fotboll", "Fotbolldirekt"]
        owner.post("/admin/nyheter/artikel", data=article | {"hidden": "true"})
        assert self.shown(owner) == ["Bollsvenskan", "Fotbolldirekt"]
        owner.post("/admin/nyheter/artikel", data=article | {"hidden": "false"})
        assert len(self.shown(owner)) == 3

    def test_sources(self, owner, network):
        """A new one is only saved if it works"""
        source = {"name": "Ny källa", "url": "https://www.svt.se/ny.xml"}
        network.feeds["www.svt.se"], working = "<h1>Ingen RSS</h1>", network.feeds["www.svt.se"]
        assert "Inget är sparat." in text(owner.post("/admin/nyheter/kallor", data=source))
        network.feeds["www.svt.se"] = working
        assert "Ny källa är en ny nyhetskälla." in text(owner.post("/admin/nyheter/kallor", data=source))
        assert "finns redan" in text(owner.post("/admin/nyheter/kallor", data=source | {"name": "ny källa"}))
        assert "börjar med https://" in text(
            owner.post("/admin/nyheter/kallor", data={"name": "X", "url": "http://localhost/"}))
        for name in ("Fotbolldirekt", "Bollsvenskan", "SVT Fotboll"):
            owner.post("/admin/nyheter/kallor/ta-bort", data={"name": name})
        owner.post("/admin/automationer/nyheter/kor")
        assert self.shown(owner) == ["Ny källa"]


    def test_what_is_not_on_the_site(self, owner, network):
        """An article about something else is collected, but only the panel shows it"""
        network.feeds = {host: feed.replace("allsvenskan", "Madrid") for host, feed in network.feeds.items()}
        owner.post("/admin/automationer/nyheter/kor")
        assert self.shown(owner) == []
        assert "Visas inte, handlar inte om våra lag eller serier" in text(owner.get("/admin/nyheter"))


class TestSettings:
    WEIGHTS = {division: str(weight) for division, weight in content.MULTIPLIERS.items()}

    def test_every_season_is_locked(self, owner, call, db):
        """As in the winter. Then there is nothing to choose between."""
        del content.files.results[NEW_SEASON]
        call(content.content_changed, db)
        page = owner.get("/admin/installningar")
        assert form_on(page)["from"] == "next" and 'value="all"' not in page.text
        assert f"{PLAYED_SEASON - 1} och {PLAYED_SEASON} är låsta och behåller sina vikter." in text(page)

    def test_the_weights(self, owner):
        """They count from the next season. A season that is locked keeps the ones that it has, until somebody opens it."""
        def points(season):
            content._checked_at = 0.0
            return owner.get(f"/api/teams/aik?season={season}").json()["team"]["weighted_points"]

        def weight(season):
            return owner.get(f"/api/divisions?season={season}").json()["multipliers"]["Allsvenskan"]

        before, form = points(PLAYED_SEASON), self.WEIGHTS | {"Allsvenskan": "6"}
        assert form_on(owner.get("/admin/installningar"))["from"] == "next"
        response = owner.post("/admin/installningar/vikter", data=form | {"from": "next"})
        assert "gäller från säsongen 2027" in text(response)
        assert (points(PLAYED_SEASON), weight(PLAYED_SEASON), weight(NEW_SEASON)) == (before, 3, 6)
        assert "Nya vikter från 2027: Allsvenskan 6,0" in text(owner.get("/admin/logg"))
        assert form_on(owner.get("/admin/installningar"))["Allsvenskan"] == "6,0"
        assert "Vikterna är som förut." in text(owner.post("/admin/installningar/vikter", data=form))

        owner.post(f"/admin/tabeller/{PLAYED_SEASON}/las/av")
        assert (points(PLAYED_SEASON), weight(PLAYED_SEASON)) == (before, 3)  # That alone moves no team
        response = owner.post("/admin/installningar/vikter", data=form | {"from": "all"})
        assert "Alla säsonger som inte är låsta är omräknade." in text(response)
        assert (points(PLAYED_SEASON), weight(PLAYED_SEASON), weight(NEW_SEASON)) == (before * 2, 6, 6)
        assert weight(PLAYED_SEASON - 1) == 3
        assert "Nya vikter för alla säsonger som inte är låsta: Allsvenskan 6,0" in text(owner.get("/admin/logg"))

    @pytest.mark.parametrize("wrong", [{"Allsvenskan": "x"}, {"Allsvenskan": "nan"}, {"Allsvenskan": "11"},
                                       {"Superettan": "3.1"}, {"Division 7": "-1"}])
    def test_weights_that_make_no_sense(self, owner, wrong):
        assert "Inget är ändrat." in text(owner.post("/admin/installningar/vikter", data=self.WEIGHTS | wrong))
        assert content.current.multipliers_for(NEW_SEASON) == content.MULTIPLIERS

    def test_accounts_for_visitors(self, owner, api_client):
        """Nobody can create one until the owner opens for it, and the site shows no way to log in until then."""
        def site():
            content._checked_at = 0.0
            answer = api_client.get("/api/seasons").json()
            return answer["can_log_in"], answer["can_register"]

        account = {"email": VISITOR, "password": PASSWORD, "name": "Vera"}
        assert site() == (False, False)  # The owner has an account, but for the panel
        closed = api_client.post("/api/auth/register", json=account)
        assert (closed.status_code, closed.json()["detail"]) == (403, "Det går inte att skapa konto än")
        owner.post("/admin/installningar/konton/pa")
        assert site() == (True, True)
        assert api_client.post("/api/auth/register", json=account).status_code == 200

        owner.post("/admin/installningar/konton/av")
        assert site() == (True, False)
        assert api_client.post("/api/auth/register", json=account | {"email": "x@example.com"}).status_code == 403
        assert api_client.post("/api/auth/login", json=account).status_code == 200  # The ones who have one keep it
        owner.post("/admin/anvandare/ta-bort", data={"email": VISITOR, "account": "true"})
        assert site() == (False, False)

    def test_what_counts_the_visits(self, owner):
        """The site asks for this before it asks the visitor"""
        def measuring():
            content._checked_at = 0.0
            return owner.get("/api/measuring").json()

        page = "/admin/installningar"
        assert measuring() == content.MEASURING and measuring()["ask"]
        for wrong in ({"google": "UA-123"}, {"google": "G-<script>"}, {"meta": "pixel"}):
            assert "Inget är ändrat." in text(owner.post(f"{page}/matning", data={"google": "", "meta": ""} | wrong))
        owner.post(f"{page}/matning", data={"google": " g-abc123 ", "meta": "1234567890"})
        assert measuring() == {"ask": True, "google": "G-ABC123", "meta": "1234567890"}
        owner.post(f"{page}/kakor/av")
        assert measuring() == {"ask": False, "google": "G-ABC123", "meta": "1234567890"}
        owner.post(f"{page}/matning", data={"google": "", "meta": ""})
        assert measuring() == {"ask": False, "google": "", "meta": ""}

    def test_the_backup(self, owner, visitor, call, db):
        """It has the content, and nothing about people"""
        owner.post("/admin/blogg/nytt", data=TestBlog.POST)
        owner.post("/admin/lag/aik", data=form_on(owner.get("/admin/lag/aik")) | {"name": "AIK Fotboll"})
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"used_setup_codes": ["x"]}})
        response = owner.get("/admin/installningar/sakerhetskopia")
        assert 'filename="fotbollsliv-2027-04-10.json"' in response.headers["content-disposition"]
        backup = response.json()
        assert backup["posts"][0]["title"] == TestBlog.POST["title"]
        assert [season["season"] for season in backup["seasons"]] == sorted(content.files.results)
        assert backup["settings"]["facts"]["aik"] == {"name": "AIK Fotboll"}
        for secret in (OWNER, VISITOR, "password", "setup"):
            assert secret not in response.text

    def test_the_backups_from_every_night(self, owner, run, clock):
        """The seven latest are there to download"""
        for _ in range(9):
            assert run("kopia")["summary"] == "Kopian är sparad."
            clock.shift(timedelta(days=1))
        clock.shift(timedelta(days=-1))
        owner.post("/admin/logga-in", data={"email": OWNER, "password": PASSWORD})  # The days have passed
        found = re.findall(r"/admin/installningar/sakerhetskopia/\w+", owner.get("/admin/installningar").text)
        assert len(found) == 7
        response = owner.get(found[-1])
        assert 'filename="fotbollsliv-2027-04-12.json"' in response.headers["content-disposition"]
        assert [season["season"] for season in response.json()["seasons"]] == sorted(content.files.results)
        assert "Kopian finns inte längre." in text(owner.get("/admin/installningar/sakerhetskopia/x"))


def test_every_page_can_be_shown(owner, call, db):
    """Also with everything on it"""
    owner.post("/admin/blogg/nytt", data=TestBlog.POST)
    TestAds().save(owner)
    for key in automation.JOBS:
        owner.post(f"/admin/automationer/{key}/kor")
    owner.post("/admin/kallor/resultat", data=TestResults.FORM)
    owner.post("/admin/lag/fc-stockholm/namn", data={"spelling": "FC Stockholm Internazionale"})
    results = automation.only_results(content.current.results[PLAYED_SEASON])
    call(automation.ask, db, {**results, "teams": results["teams"][1:]}, ["Borta ur tabellen: IK Sirius"])
    question, post, ad, social_post = (
        call(db[name].find_one, {}) for name in ("approvals", "posts", "ads", "social_posts"))
    paths = [path for method, path, _ in ALL_PAGES if method == "GET" and "/x" not in path]
    paths += [f"/admin/blogg/{post['_id']}", "/admin/blogg/nytt", f"/admin/annonser/{ad['_id']}",
              f"/admin/godkann/{question['_id']}", "/admin/godkann?visa=klara", "/admin/lag/fc-stockholm",
              "/admin/lag?visa=nya", f"/admin/inlagg/{social_post['_id']}", f"/admin/inlagg/{social_post['_id']}/x.jpg",
              "/admin/inlagg?visa=skickade", "/admin/inlagg?visa=mallar",
              *(f"/admin/inlagg/nytt?mall={key}" for key in social.TEMPLATES),
              *(f"/admin/automationer/{key}" for key in automation.JOBS)]
    assert len(paths) > 25
    for path in paths:
        assert owner.get(path).status_code == 200, path


def test_dates_in_swedish(clock):
    """The clock is 05:30 in Sweden on Saturday 10 April 2027"""
    def when(*moment):
        return swedish.when(datetime(*moment, tzinfo=timezone.utc))
    assert when(2027, 4, 10, 3, 30) == "i dag 05.30"
    assert when(2027, 4, 9, 22, 5) == "i dag 00.05"
    assert when(2027, 4, 9, 21, 55) == "i går 23.55"
    assert when(2027, 4, 11, 3, 30) == "i morgon 05.30"
    assert when(2027, 3, 1, 12, 0) == "1 mars 13.00"
    assert when(2026, 12, 31, 12, 0) == "31 dec 2026 13.00"
    clock.move_to(datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc))
    assert when(2027, 1, 1, 12, 0) == "1 jan 13.00"  # Everybody knows which one
    clock.move_to(datetime(2027, 4, 10, 3, 30, tzinfo=timezone.utc))
    assert swedish.weekday(database.now_utc()) == "Lördag 10 april"
    assert (swedish.date_of("2027-01-03"), swedish.date_of("2026-12-31")) == ("3 januari", "31 december 2026")


def test_numbers_in_swedish():
    assert swedish.thousands(12345) == "12\N{NO-BREAK SPACE}345"
    assert (swedish.decimal(3), swedish.decimal(1192)) == ("3,0", "1\N{NO-BREAK SPACE}192,0")
    assert [swedish.in_words(count) for count in (0, 1, 12, 13)] == ["noll", "en", "tolv", "13"]
    assert swedish.listed(["AIK"]) == "AIK"
    assert swedish.listed(["AIK", "Gais", "Örgryte IS"]) == "AIK, Gais och Örgryte IS"
    assert swedish.listed(["AIK", "Gais", "Örgryte IS"], 1) == "AIK och 2 till"
    assert sorted(["Örebro", "Ängelholm", "Åtvidaberg", "Zeta"], key=swedish.alphabetical) == [
        "Zeta", "Åtvidaberg", "Ängelholm", "Örebro"]
