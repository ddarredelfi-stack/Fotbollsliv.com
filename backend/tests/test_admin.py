"""
Tests the admin panel the way a browser uses it: open a page, send a form and see what visitors get after that.
"""
import html
import re
from datetime import datetime, timedelta, timezone

import httpx
import pytest

import accounts
import admin
import admin_content
import automation
import colors
import content
import database
import server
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


ALL_PAGES = [(method, path, route) for method in ("GET", "POST") for router in (admin.router, admin_content.router)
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
        for path in ("finns-inte", "automationer/x", "tabeller/1900", f"tabeller/{PLAYED_SEASON}/lag/x", "blogg/x",
                     "annonser/x"):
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
        assert "Hej, Olga" in text(response)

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
        """An account from the app gets a new password, since we do not know whose it is"""
        form = {"name": "Vera", "email": VISITOR, "password": "ett annat lösenord", "role": "editor"}
        assert "Vera kan logga in" in text(owner.post("/admin/anvandare", data=form))
        assert call(db["users"].find_one, {"_id": VISITOR})["role"] == "editor"
        assert owner.get("/api/auth/me", headers={"X-Session-Token": visitor}).status_code == 401

        assert "Vera har inte längre tillgång" in text(owner.post("/admin/anvandare/ta-bort", data={"email": VISITOR}))
        owner.cookies.clear()
        login = {"email": VISITOR, "password": "ett annat lösenord"}
        assert owner.post("/admin/logga-in", data=login).status_code == 403

    def test_remove_an_account(self, owner, visitor, call, db):
        """For a visitor who asks for it"""
        assert VISITOR in text(owner.get("/admin/anvandare?q=Visitor"))
        owner.post("/admin/anvandare/ta-bort", data={"email": VISITOR, "account": "true"})
        assert call(db["users"].find_one, {"_id": VISITOR}) is None
        assert owner.get("/api/auth/me", headers={"X-Session-Token": visitor}).status_code == 401
        assert VISITOR not in text(owner.get("/admin/logg"))

    def test_there_is_always_an_owner(self, owner, call, db):
        owner.post("/admin/anvandare/ta-bort", data={"email": OWNER, "account": "true"})
        owner.post("/admin/anvandare", data={"name": "O", "email": OWNER, "password": PASSWORD, "role": "editor"})
        assert call(db["users"].find_one, {"_id": OWNER})["role"] == "owner"

    def test_change_password(self, owner, call, db):
        """Everybody else who is logged in with the old one is logged out"""
        copy = owner.cookies[admin.COOKIE]
        response = owner.post("/admin/konto", data={"old": "fel", "new": "mitt nya lösenord"})
        assert "Det nuvarande lösenordet stämmer inte" in text(response)
        assert owner.post("/admin/konto", data={"old": PASSWORD, "new": "mitt nya lösenord"}).url.path == "/admin"
        owner.cookies.clear()
        owner.cookies.set(admin.COOKIE, copy, path="/admin")
        assert owner.get("/admin").url.path == "/admin/logga-in"
        login = {"email": OWNER, "password": "mitt nya lösenord"}
        assert owner.post("/admin/logga-in", data=login).url.path == "/admin"


# --- What somebody has to do ---

class TestTodo:

    @pytest.fixture
    def todos(self, owner, tick, monkeypatch):
        """The list, on a morning when everything has just run"""
        content.current.results.pop(NEW_SEASON)
        everybody = {team["team_id"]: ["#0000ff", "#ffffff"] for team in content.get_entries("teams", PLAYED_SEASON)}
        monkeypatch.setattr(colors, "FOUND", everybody)
        tick()

        def read():
            page = owner.get("/admin").text
            lines = re.search(r'<ol class="todo-list">(.*?)</ol>', page, re.DOTALL)
            found = re.findall(r'<a href="(.*?)"><b>\d+</b><span>(.*?)<small>(.*?)</small>', lines[1]) if lines else []
            # The menu must say the same as the list
            counts = re.findall(r"<span>([^<]*)</span>\s*<b class=\"count\">(\d+)</b>", page)
            assert sum(int(count) for _, count in counts) == len(found)
            return [(url, html.unescape(title), area) for url, title, area in found]
        return read

    def test_nothing_to_do(self, owner, todos):
        assert todos() == []
        assert "Inget väntar på dig. Allt sköter sig självt." in text(owner.get("/admin"))

    def test_the_schedule_has_stopped(self, todos, clock, tick):
        clock.shift(timedelta(minutes=70))
        assert todos() == [("/admin/automationer",
                            "Automatiken har stannat. Den hördes av senast i dag 05:30.", "Automationer")]
        tick()
        assert todos() == []

    def test_the_emergency_stop(self, owner, todos, tick):
        owner.post("/admin/nodstopp", data={"stop": "true"})
        assert [title for _, title, _ in todos()] == ["Nödstoppet är på. Inget uppdateras av sig självt."]
        assert tick(days=1) == {}
        owner.post("/admin/nodstopp", data={"stop": "false"})
        assert todos() == []
        assert len(tick(minutes=10)) == 4

    def test_an_automation_that_does_not_work(self, owner, todos, tick, network):
        """Not until it has tried a few times by itself"""
        working, network.feeds = network.feeds, dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        for _ in range(3):
            assert tick(minutes=30)["nyheter"] == "failed"
            assert todos() == []
        tick(minutes=30)
        assert todos() == [("/admin/automationer/nyheter", "Nyheter fungerar inte sedan i dag 06:00", "Automationer")]
        assert "Ingen av nyhetskällorna svarar." in text(owner.get("/admin/automationer/nyheter"))
        network.feeds = working
        owner.post("/admin/automationer/nyheter/kor")
        assert todos() == []

    def test_an_automation_that_is_turned_off(self, owner, todos, tick, network):
        """Somebody has chosen that, so it is nothing to do"""
        network.feeds = dict.fromkeys(network.feeds, httpx.ConnectError("down"))
        for _ in range(4):
            tick(minutes=30)
        owner.post("/admin/automationer/nyheter", data={"often": "30"})
        assert todos() == []
        assert "nyheter" not in tick(hours=2)

    def test_a_silent_news_source(self, owner, todos, tick, network):
        network.feeds["www.svt.se"] = httpx.ConnectError("down")
        tick(minutes=30)
        assert todos() == []
        tick(hours=25)
        assert todos() == [("/admin/nyheter", "SVT Fotboll har inte svarat sedan i går 06:00", "Nyheter")]
        owner.post("/admin/nyheter/kallor/av", data={"name": "SVT Fotboll"})
        assert todos() == []

    def test_a_team_without_a_county(self, owner, todos, call, db):
        """The page of the team suggests an old team with nearly the same name"""
        results = automation.only_results(content.current.results[PLAYED_SEASON])
        teams = [team | {"team_name": "Bodens Bollklubb", "county": ""} if team["team_name"] == "Bodens BK" else team
                 for team in results["teams"]]
        call(automation.save_season, db, {**results, "teams": teams}, "Automatiken")
        assert todos() == [(f"/admin/tabeller/{PLAYED_SEASON}", f"{what} saknas för Bodens Bollklubb", "Tabeller")
                           for what in ("Län", "Färger")]

        page = f"/admin/tabeller/{PLAYED_SEASON}/lag/bodens-bollklubb"
        assert "Välj ett län." in text(owner.post(page, data={"name": "Bodens BK", "county": "Atlantis"}))
        assert "Det finns redan ett lag som heter AIK" in text(
            owner.post(page, data={"name": "AIK", "county": "Norrbotten"}))
        assert "Bodens BK är sparat" in text(owner.post(page, data={"name": "Bodens BK", "county": "Norrbotten"}))
        assert todos() == []
        team = owner.get(f"/api/team?name=Bodens BK&season={PLAYED_SEASON}").json()["team"]
        assert (team["team_id"], team["county"]) == ("bodens-bk", "Norrbotten")

    def test_a_team_without_colors(self, owner, todos, monkeypatch):
        """Its scarf is grey until somebody has chosen"""
        def scarf(team_id):
            return owner.get(f"/api/teams/{team_id}").json()["team"]["colors"]

        for team_id in ("bodens-bk", "aik"):
            monkeypatch.delitem(colors.FOUND, team_id)
        content.current.__post_init__()
        list_page = f"/admin/tabeller/{PLAYED_SEASON}"
        assert todos() == [(list_page, "Färger saknas för AIK, Bodens BK", "Tabeller")]
        assert "Färger saknas för 2 lag" in text(owner.get(list_page))

        page, team = f"{list_page}/lag/bodens-bk", {"name": "Bodens BK", "county": "Norrbotten"}
        assert scarf("bodens-bk")[:2] == colors.UNKNOWN
        assert "Välj två färger." in text(owner.post(page, data=team | {"color": "red", "stripes": "#ffffff"}))
        versions = text(owner.get(list_page)).count("Som det var före")
        owner.post(page, data=team | {"color": "#208040", "stripes": "#ffffff"})
        assert scarf("bodens-bk") == ["#208040", "#ffffff", "#ffffff"]
        assert 'value="#208040"' in owner.get(page).text
        assert text(owner.get(list_page)).count("Som det var före") == versions  # The results are the same
        assert todos() == [(list_page, "Färger saknas för AIK", "Tabeller")]
        assert "Bodens BK har fått nya färger på sin halsduk" in text(owner.get("/admin/logg"))

        # A new name takes the colours along
        owner.post(page, data=team | {"name": "Boden", "color": "#208040", "stripes": "#ffffff"})
        assert scarf("boden") == ["#208040", "#ffffff", "#ffffff"]

        # Nobody has chosen the grey
        owner.post(f"{list_page}/lag/aik", data={"name": "AIK", "county": "Stockholm",
                                                 "color": colors.UNKNOWN[0], "stripes": colors.UNKNOWN[1]})
        assert todos() == [(list_page, "Färger saknas för AIK", "Tabeller")]

    @pytest.mark.parametrize("answer, goals", [("yes", 1), ("no", 0)])
    def test_an_approval(self, owner, todos, call, db, answer, goals):
        """The old table is shown until somebody has answered"""
        def scored():
            content._checked_at = 0.0
            return owner.get(f"/api/team?name=AIK&season={PLAYED_SEASON}").json()["team"]["goals_for"]
        before = scored()
        old = automation.only_results(content.current.results[PLAYED_SEASON])
        teams = [t | {"wins": t["wins"] - 1, "goals_for": t["goals_for"] + 1} if t["team_name"] == "AIK" else t
                 for t in old["teams"]]
        new = {**old, "teams": teams}
        call(automation.ask, db, new, automation.reasons_to_ask(old, new))
        (url, title, area), = todos()
        assert (title, area) == (f"Säsongen {PLAYED_SEASON}: AIK har spelat 29 matcher, förut 30", "Godkännanden")
        assert "1 lag ändras" in text(owner.get(url))
        assert scored() == before

        owner.post(url, data={"answer": answer})
        assert todos() == []
        assert scored() == before + goals
        assert "redan besvarad" in text(owner.post(url, data={"answer": "yes"}))
        assert scored() == before + goals

        if answer == "yes":
            version, = call(db["season_versions"].find({}).to_list)
            owner.post(f"/admin/tabeller/{PLAYED_SEASON}/tillbaka/{version['_id']}")
            assert scored() == before


# --- Control the automations ---

class TestAutomations:

    def test_change_the_schedule(self, owner, tick):
        tick()
        page = "/admin/automationer/tabeller"
        owner.post(page, data={"on": "true", "wait_for_yes": "true", "often": "day-6", "at": "21:15"})
        shown = text(owner.get(page))
        assert "Nästa gång i morgon 21:15" in shown  # It is a Saturday
        assert "Varje söndag 21:15" in text(owner.get("/admin/automationer"))
        assert "Tabeller och skytteliga: på, varje söndag 21:15, frågar alltid först" in text(owner.get("/admin/logg"))
        assert "tabeller" not in tick(days=1)
        assert "tabeller" in tick(hours=16)

    @pytest.mark.parametrize("form", [
        {"often": "day", "at": "25:00"}, {"often": "day"}, {"often": "0"}, {"often": "x"},
    ])
    def test_a_schedule_that_does_not_exist(self, owner, call, db, form):
        owner.post("/admin/automationer/tabeller", data={"on": "true"} | form)
        assert call(db["automations"].find_one, {"_id": "tabeller"}) is None

    def test_run_now(self, owner, call, db):
        """The history says who did it"""
        shown = text(owner.post("/admin/automationer/stadning/kor"))
        assert shown.startswith("Det fanns inget att ta bort.")
        assert "i dag 05:30 · startad av Olga Ägare" in shown
        call(db["automations"].update_one, {"_id": "stadning"},
             {"$set": {"running_until": database.now_utc() + timedelta(minutes=5)}})
        assert "Den kör redan." in text(owner.post("/admin/automationer/stadning/kor"))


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
            "category": "Analys", "published_at": "2027-04-10T05:30:00+02:00",
        }
        page = f"/admin/blogg/{post['id']}"
        assert 'value="2027-04-10T05:30"' in owner.get(page).text
        owner.post(page, data=self.POST | {"title": "Nytt", "published_at": "2027-04-01T00:10"})
        assert [(p["id"], p["title"], p["published_at"][:10]) for p in self.shown(owner)] == [
            (post["id"], "Nytt", "2027-04-01")]
        owner.post(f"{page}/ta-bort")
        assert self.shown(owner) == []

    def test_drafts_and_schedules(self, owner, clock):
        owner.post("/admin/blogg/nytt", data=self.POST | {"action": "draft", "excerpt": "", "text": ""})
        owner.post("/admin/blogg/nytt", data=self.POST | {"title": "Senare", "published_at": "2027-04-10T12:00"})
        assert self.shown(owner) == []
        assert "Publiceras i dag 12:00" in text(owner.get("/admin/blogg"))
        clock.shift(timedelta(hours=7))
        assert [post["title"] for post in self.shown(owner)] == ["Senare"]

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
        assert "Annonsör är sparad (visas)." in text(self.save(owner))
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
        assert "Startar 2027-04-11" in text(owner.get("/admin/annonser"))
        seen = []
        for _ in range(4):
            seen.append(len(self.shown(owner)))
            clock.shift(timedelta(days=1))
        assert seen == [0, 1, 1, 0]
        assert "Slut" in text(owner.get("/admin/annonser"))

    @pytest.mark.parametrize("fields, problem", [
        ({"name": " "}, "Fyll i ett namn"),
        ({"link_url": "javascript:alert(1)"}, "Länken måste börja med https://"),
        ({"link_url": "http://example.com"}, "Länken måste börja med https://"),
        ({"link_url": "https://[example.com"}, "Länken måste börja med https://"),
        ({"image": None}, "Välj en bild"),
        ({"image": b"<svg onload='alert(1)'></svg>"}, "formatet PNG, JPG, GIF eller WebP"),
        ({"image": PNG + b"0" * admin_content.IMAGE_MAX_BYTES}, "Bilden är för stor"),
        ({"starts_on": "2027-05-02", "ends_on": "2027-05-01"}, "Slutdatumet är före startdatumet"),
    ])
    def test_problems(self, owner, call, db, fields, problem):
        response = self.save(owner, **fields)
        assert (response.status_code, problem in text(response)) == (400, True)
        assert self.shown(owner) == []
        assert call(db["images"].count_documents, {}) == 0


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


class TestSettings:
    WEIGHTS = {division: str(weight) for division, weight in content.MULTIPLIERS.items()}

    def test_the_weights(self, owner):
        """The ranking changes at once, and the page about the site shows the new ones"""
        def points():
            content._checked_at = 0.0
            return owner.get("/api/team?name=AIK&season=2026").json()["team"]["weighted_points"]
        before = points()
        owner.post("/admin/installningar/vikter", data=self.WEIGHTS | {"Allsvenskan": "6"})
        assert points() == before * 2
        assert owner.get("/api/divisions").json()["multipliers"]["Allsvenskan"] == 6
        assert "Nya vikter: Allsvenskan 6" in text(owner.get("/admin/logg"))

    @pytest.mark.parametrize("wrong", [{"Allsvenskan": "x"}, {"Allsvenskan": "nan"}, {"Allsvenskan": "11"},
                                       {"Superettan": "3.1"}, {"Division 7": "-1"}])
    def test_weights_that_make_no_sense(self, owner, wrong):
        assert "Inget är ändrat." in text(owner.post("/admin/installningar/vikter", data=self.WEIGHTS | wrong))
        assert content.current.multipliers == content.MULTIPLIERS

    def test_accounts_for_visitors(self, owner, api_client):
        """Nobody can create one until the owner opens for it"""
        account = {"email": VISITOR, "password": PASSWORD, "name": "Vera"}
        closed = api_client.post("/api/auth/register", json=account)
        assert (closed.status_code, closed.json()["detail"]) == (403, "Det går inte att skapa konto än")
        owner.post("/admin/installningar/konton", data={"allow": "true"})
        assert api_client.post("/api/auth/register", json=account).status_code == 200

        owner.post("/admin/installningar/konton", data={"allow": "false"})
        assert api_client.post("/api/auth/register", json=account | {"email": "x@example.com"}).status_code == 403
        assert api_client.post("/api/auth/login", json=account).status_code == 200  # The ones who have one keep it

    def test_the_backup(self, owner, visitor, call, db):
        """It has the content, and nothing about people"""
        owner.post("/admin/blogg/nytt", data=TestBlog.POST)
        owner.post("/admin/tabeller/2026/lag/aik", data={"name": "AIK Fotboll", "county": "Stockholm"})
        call(db["settings"].update_one, {"_id": "site"}, {"$set": {"used_setup_codes": ["x"]}})
        response = owner.get("/admin/installningar/sakerhetskopia")
        assert 'filename="fotbollsliv-2027-04-10.json"' in response.headers["content-disposition"]
        backup = response.json()
        assert backup["posts"][0]["title"] == TestBlog.POST["title"]
        assert [season["season"] for season in backup["seasons"]] == sorted(content.files.results)
        assert "AIK Fotboll" in {team["team_name"] for team in backup["seasons"][-2]["teams"]}
        for secret in (OWNER, VISITOR, "password", "setup"):
            assert secret not in response.text


def test_every_page_can_be_shown(owner, call, db):
    """Also with everything on it"""
    owner.post("/admin/blogg/nytt", data=TestBlog.POST)
    TestAds().save(owner)
    for key in automation.JOBS:
        owner.post(f"/admin/automationer/{key}/kor")
    post, ad = call(db["posts"].find_one, {}), call(db["ads"].find_one, {})
    paths = [path for method, path, _ in ALL_PAGES if method == "GET" and not path.endswith("/x")]
    paths += [f"/admin/blogg/{post['_id']}", "/admin/blogg/nytt", f"/admin/annonser/{ad['_id']}", "/admin/annonser/ny",
              "/admin/tabeller/2026/lag/aik", *(f"/admin/automationer/{key}" for key in automation.JOBS)]
    assert len(paths) > 20
    for path in paths:
        assert owner.get(path).status_code == 200, path


def test_dates_in_swedish(clock):
    """The clock is 05:30 in Sweden on Saturday 10 April 2027"""
    def when(*moment):
        return admin.when(datetime(*moment, tzinfo=timezone.utc))
    assert when(2027, 4, 10, 3, 30) == "i dag 05:30"
    assert when(2027, 4, 9, 22, 5) == "i dag 00:05"
    assert when(2027, 4, 9, 21, 55) == "i går 23:55"
    assert when(2027, 4, 11, 3, 30) == "i morgon 05:30"
    assert when(2027, 3, 1, 12, 0) == "1 mars 13:00"
    assert when(2026, 12, 31, 12, 0) == "31 dec 2026 13:00"
    assert admin.long_date(database.now_utc()) == "Lördag 10 april · vecka 14"
    assert admin.thousands(12345) == "12\N{NO-BREAK SPACE}345"
