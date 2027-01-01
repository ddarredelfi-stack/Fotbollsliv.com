"""
Tests what the panel knows about the site from Google: the key, the questions, what is saved every morning and the pages.
Google is an imitation in conftest.py. It checks the signature and has the same answers as in their documentation.
"""
import base64
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import admin
import automation
import content
import google_api
import google_numbers
import groups
import sharing
from conftest import NEW_SEASON, PLAYED_SEASON, FakeGoogle
from test_admin import EDITOR, browser, form_on, known, log_in, owner, text, todos  # noqa: F401

UTC = timezone.utc
SITE = "https://fotbollsliv.com"
LAST = "2027-04-07"  # The last day that Google has counted, when the clock is on 10 April
NOT_LET_IN = {"error": {"code": 403, "message": "User does not have sufficient permission.", "status": "PERMISSION_DENIED"}}
TOKEN, API = "oauth2.googleapis.com", "googleapis.com"


@pytest.fixture
def key(monkeypatch):
    """Save something in the variable on the server"""
    return lambda text: monkeypatch.setattr(google_api, "GOOGLE_SERVICE_ACCOUNT_JSON", text)


def ask(call, question, *what):
    """Ask Google one thing"""
    async def connect_and_ask():
        async with google_api.connect() as client:
            return await question(client, *what)
    return call(connect_and_ask)


# --- The key ---

class TestKey:
    FILE = json.dumps(FakeGoogle().file, indent=2)

    @pytest.mark.parametrize("change", [
        lambda text: text,
        lambda text: f"\n  {text}\n",
        lambda text: json.dumps(json.loads(text)),
        lambda text: base64.b64encode(text.encode()).decode(),
        lambda text: base64.urlsafe_b64encode(text.encode()).decode().rstrip("="),
        lambda text: text.strip()[1:-1],  # Without the brackets
        lambda text: text[:-1],
        lambda text: json.dumps(json.loads(text))[2:-2],  # and without the first and the last quotation mark
        lambda text: text.replace('"', "”"),
        lambda text: text.replace("\\n", "\n"),  # Real line breaks in the middle of a value
        lambda text: text.replace("\\n", "\\\\n"),
        lambda text: f"GOOGLE_SERVICE_ACCOUNT_JSON='{text}'",
    ])
    def test_the_ways_to_paste_it(self, key, change):
        key(change(self.FILE))
        assert google_api.read_key()["private_key"] == json.loads(self.FILE)["private_key"]
        assert (google_api.account(), google_api.problem_with_key()) == (FakeGoogle.ACCOUNT, "")

    @pytest.mark.parametrize("saved, problem", [
        (None, "Nyckeln saknas i Vercel."), ("  ", "Nyckeln saknas i Vercel."),
        ("hemligt", "Nyckeln i Vercel går inte att läsa (7 tecken, det första är U+0068)."),
        ('{"a": "hemligt"', "Nyckeln i Vercel saknar client_email och private_key."),
        ('["hemligt"]', "Nyckeln i Vercel går inte att läsa (11 tecken, det första är U+005B)."),
        ("====", "Nyckeln i Vercel saknar client_email och private_key."),
        ('{"client_email": "a@example.com", "private_key": 5}', "Nyckeln i Vercel saknar private_key."),
    ])
    def test_something_else(self, key, saved, problem):
        """The panel shows the problem, so it must not say what is in the variable"""
        key(saved)
        assert google_api.problem_with_key().startswith(problem)
        assert "hemligt" not in google_api.problem_with_key() and google_api.account() == ""

    @pytest.mark.parametrize("pem", [
        "", "x", "-----BEGIN PRIVATE KEY-----\nMIIE\n-----END PRIVATE KEY-----\n",
        json.loads(FILE)["private_key"][:-200] + "-----END PRIVATE KEY-----\n",
    ])
    def test_a_part_is_missing(self, key, google, call, pem):
        key(json.dumps(google.file | {"private_key": pem or " "}))
        with pytest.raises(google_api.WrongKey, match="Nyckeln i Vercel är inte hel"):
            ask(call, google_api.find_site)
        assert google.asked == []


# --- Asking ---

class TestAsking:

    @pytest.mark.parametrize("answer, problem, words, url", [
        (httpx.Response(403, json=NOT_LET_IN), google_api.Closed, "Kontot är inte tillagt för fotbollsliv.com", ""),
        (httpx.Response(404, json={"error": {"code": 404, "message": "Not found"}}), google_api.Closed, "Kontot är inte", ""),
        (httpx.Response(403, json={"error": {"code": 403, "message": "Off", "details": [{"reason": "SERVICE_DISABLED"}]}}),
         google_api.Closed, "Google Search Console API är inte påslaget",
         "https://console.cloud.google.com/apis/library/searchconsole.googleapis.com"),
        (httpx.Response(403, json={"error": {"code": 403, "message": "Off", "errors": [{"reason": "accessNotConfigured"}]}}),
         google_api.Closed, "är inte påslaget", "https://console.cloud.google.com/apis/library/searchconsole.googleapis.com"),
        (httpx.Response(403, json={"error": {"code": 403, "message": "Stop", "errors": [{"reason": "quotaExceeded"}]}}),
         google_api.TooMany, "så många frågor", ""),
        (httpx.Response(429, json={"error": {"code": 429, "message": "Stop"}}), google_api.TooMany, "så många frågor", ""),
        (httpx.Response(401, json={"error": {"code": 401, "message": "No"}}), google_api.WrongKey, "känner inte igen", ""),
        (httpx.Response(500, json={"error": {"code": 500, "message": "Oh"}}), google_api.NoAnswer, "svarar inte", ""),
        (httpx.Response(502, text="<html>Bad gateway</html>"), google_api.NoAnswer, "svarar inte", ""),
        (httpx.Response(200, text="<html>"), google_api.NoAnswer, "svarar inte", ""),
        (httpx.Response(200, json=[1]), google_api.NoAnswer, "svarar inte", ""),
        (httpx.ReadTimeout("slow"), google_api.NoAnswer, "svarar inte", ""),
        (httpx.Response(400, json={"error": {"code": 400, "message": "Bad date"}}), google_api.GoogleError, "400: Bad date", ""),
    ])
    def test_what_can_go_wrong(self, google, call, answer, problem, words, url):
        google.problems["sites"] = answer
        with pytest.raises(google_api.GoogleError, match=words) as found:
            ask(call, google_api.find_site)
        assert (type(found.value), found.value.url) == (problem, url)

    def test_a_key_that_somebody_has_removed(self, google, call):
        google.problems["token"] = httpx.Response(400, json={"error": "invalid_grant", "error_description": "Invalid JWT"})
        with pytest.raises(google_api.WrongKey, match="Google känner inte igen nyckeln"):
            ask(call, google_api.find_site)

    def test_the_log_does_not_have_the_key(self, google, call, caplog):
        google.problems["token"] = httpx.Response(400, json={"error": "invalid_grant", "error_description": "Invalid JWT"})
        with pytest.raises(google_api.WrongKey):
            ask(call, google_api.find_site)
        assert "Invalid JWT" in caplog.text and "PRIVATE" not in caplog.text and "assertion" not in caplog.text

    @pytest.mark.parametrize("sites, site", [
        ({"https://www.fotbollsliv.com/": "siteFullUser", "sc-domain:fotbollsliv.com": "siteRestrictedUser"},
         "sc-domain:fotbollsliv.com"),
        ({"https://www.fotbollsliv.com/": "siteFullUser", "https://example.com/": "siteOwner"}, "https://www.fotbollsliv.com/"),
        ({"sc-domain:fotbollsliv.com": "siteUnverifiedUser", f"{SITE}/": "siteOwner"}, f"{SITE}/"),
        ({"sc-domain:fotbollsliv.com": "siteUnverifiedUser"}, None), ({"sc-domain:fotbollsliv.com": "SITE_UNVERIFIED_USER"}, None),
        ({"sc-domain:fotbollsliv.com": "SITE_RESTRICTED_USER"}, "sc-domain:fotbollsliv.com"),
        ({"https://example.com/": "siteOwner"}, None), ({}, None),
    ])
    def test_find_the_site(self, google, call, sites, site):
        google.sites = sites
        if site:
            assert ask(call, google_api.find_site) == site
        else:
            with pytest.raises(google_api.Closed, match="Kontot är inte tillagt för fotbollsliv.com i Search Console än."):
                ask(call, google_api.find_site)

    @pytest.mark.parametrize("name", ["firstIncompleteDate", "first_incomplete_date"])
    def test_the_last_day(self, google, call, clock, name):
        """It is still 9 April in California. Without an answer it is three days before that."""
        site, google.not_done_is_called = "sc-domain:fotbollsliv.com", name
        assert ask(call, google_api.find_last_day, site) == date(2027, 4, 7)
        google.not_done = None
        assert ask(call, google_api.find_last_day, site) == date(2027, 4, 6)

    @pytest.mark.parametrize("found, why", [
        ({"verdict": "PASS"}, ""),
        ({"verdict": "NEUTRAL", "lastCrawlTime": "2027-04-01T08:00:00Z"}, "refused"),
        ({"verdict": "NEUTRAL"}, "unread"),
        ({"verdict": "NEUTRAL", "pageFetchState": "PAGE_FETCH_STATE_UNSPECIFIED", "indexingState": "INDEXING_STATE_UNSPECIFIED",
          "robotsTxtState": "ROBOTS_TXT_STATE_UNSPECIFIED"}, "unread"),
        ({"verdict": "NEUTRAL", "lastCrawlTime": "1970-01-01T00:00:00Z"}, "unread"),
        ({"verdict": "NEUTRAL", "lastCrawlTime": "2027-04-01T08:00:00Z", "googleCanonical": "a", "userCanonical": "b"}, "same"),
        ({"verdict": "FAIL", "pageFetchState": "NOT_FOUND"}, "missing"), ({"verdict": "FAIL", "pageFetchState": "SOFT_404"}, "missing"),
        ({"verdict": "FAIL", "pageFetchState": "SERVER_ERROR"}, "broken"),
        ({"verdict": "NEUTRAL", "indexingState": "BLOCKED_BY_HTTP_HEADER"}, "closed"),
        ({"verdict": "NEUTRAL", "robotsTxtState": "DISALLOWED"}, "closed"),
        ({"verdict": "NEUTRAL", "pageFetchState": "BLOCKED_ROBOTS_TXT"}, "closed"),
        ({}, "unread"),
    ])
    def test_why_a_page_is_not_there(self, found, why):
        assert google_api.why_not(found) == why
        assert why in ("", *admin_google_texts())

    @pytest.mark.parametrize("path, is_ours", [
        ("https://www.fotbollsliv.com/sitemap.xml", True), ("https://fotbollsliv.com/sitemap.xml", True),
        ("https://fotbollsliv.com/old.xml", False), ("https://example.com/sitemap.xml", False),
    ])
    def test_the_list_of_our_pages(self, google, call, path, is_ours):
        google.sitemaps = [{"path": path, "lastDownloaded": "2027-04-09T01:12:00.123Z", "errors": "1", "warnings": "2",
                            "contents": [{"type": "web", "submitted": "171", "indexed": "0"}]}]
        assert ask(call, google_api.find_sitemap, "sc-domain:fotbollsliv.com") == ({
            "fetched_at": datetime(2027, 4, 9, 1, 12, 0, 123000, tzinfo=UTC), "problems": 3, "pages": 171} if is_ours else None)

    def test_five_questions_at_a_time(self, google, call):
        google.reports = {"": [[3]], "deviceCategory": [["mobile", 2], ["desktop", 1]]}
        questions = [google_api.question(date(2027, 4, 1), date(2027, 4, 7), "sessions", by=by)
                     for by in ("", "deviceCategory", "", "", "", "region", "")]
        assert ask(call, google_api.count_visits, "123456789", questions) == [
            [[3.0]], [["mobile", 2.0], ["desktop", 1.0]], [[3.0]], [[3.0]], [[3.0]], [], [[3.0]]]
        assert google.count("visits") == 2


def admin_google_texts():
    import admin_google
    return admin_google.WHY


# --- Our pages ---

class TestPages:

    def test_every_page_has_a_name(self):
        assert all(google_numbers.is_ours(page) for page in sharing.every_page())
        assert set(sharing.PAGES) <= set(google_numbers.NAMES)

    @pytest.mark.parametrize("address, page", [
        (f"{SITE}/", ""), ("https://www.fotbollsliv.com", ""), (f"{SITE}/lag/umea-ff?utm=x#top", "lag/umea-ff"),
        (f"{SITE}/tabell/", "tabell"), ("/lag/umea-ff", "lag/umea-ff"),
        (f"{SITE}/lag/kosta-if-sm%C3%A5land%20syd-div4", "lag/kosta-if-småland syd-div4"),
    ])
    def test_the_page_of_an_address(self, address, page):
        assert google_numbers.page_of(address) == page

    def test_what_the_pages_are_called(self):
        content.current.posts.append({"_id": "serien-a1b", "title": "Serien börjar", "draft": False,
                                      "published_at": datetime(2026, 1, 1, tzinfo=UTC)})
        found = [google_numbers.about_page(page) for page in ("", "lag/umea-ff", "blogg/serien-a1b", "lag/kosta-if", "blogg/x")]
        assert [(page["name"], page["icon"], bool(page["shirt"])) for page in found] == [
            ("Startsidan", "home", False), ("Umeå FF", "shirt", True), ("Serien börjar", "pen", False),
            ("/lag/kosta-if", "clock", False), ("/blogg/x", "clock", False)]

    def test_the_same_rules_as_the_site(self):
        """What happens with an old address is decided in vercel.json, and for a team by the page itself"""
        rules = json.loads((Path(__file__).parents[2] / "vercel.json").read_text("utf-8"))["redirects"]
        for page in ("mer", "maratontabell", "spelare/viktor-gyokeres", "annonsera", "logga-in", "registrera",
                     "lag/helsingborgs-if-superettan", "lag/umea-ff-div2-norra-norrland", "spelare", "mer/x", "x"):
            leads_to = None
            for rule in rules:
                pattern = re.sub(r":team(\(.+?\))", r"(?P<team>.+?)", rule["source"])
                if found := re.fullmatch(pattern, f"/{page}"):
                    leads_to = rule["destination"].replace(":team", found.groupdict().get("team") or "").lstrip("/")
            assert google_numbers.where_it_leads(page) == leads_to, page
        assert google_numbers.where_it_leads("lag/sleipner") == "lag/ik-sleipner"
        assert google_numbers.where_it_leads("lag/kosta-if-smaland sydvastra-div4") is None

    @pytest.mark.parametrize("address, is_live", [
        ("https://fotbollsliv.com", True), ("https://www.fotbollsliv.com", True), ("https://fotbollsliv.vercel.app", False),
        ("https://fotbollsliv.com.example.com", False), ("", False),
    ])
    def test_the_site_for_tests_is_not_in_google(self, monkeypatch, address, is_live):
        monkeypatch.setattr(google_numbers, "SITE_URL", address)
        assert google_numbers.is_live() is is_live


# --- The numbers ---

class TestNumbers:

    def test_periods(self):
        """The same number of Saturdays in both"""
        now, before = google_numbers.periods(date(2027, 4, 7))
        assert (now, before) == ((date(2027, 3, 11), date(2027, 4, 7)), (date(2027, 2, 11), date(2027, 3, 10)))

    def test_one_row_for_each_page(self):
        assert google_numbers.add_up([
            {"page": f"{SITE}/tabell", "clicks": 1, "views": 10, "place": 2.0},
            {"page": f"{SITE}/", "clicks": 3, "views": 5, "place": 1.0},
            {"page": "https://www.fotbollsliv.com/tabell/", "clicks": 4, "views": 30, "place": 6.0},
            {"page": f"{SITE}/om", "clicks": 0, "views": 0, "place": 0},
        ]) == [{"page": "tabell", "clicks": 5, "views": 40, "place": 5.0}, {"page": "", "clicks": 3, "views": 5, "place": 1.0},
               {"page": "om", "clicks": 0, "views": 0, "place": 0}]

    def test_almost_on_the_first_page(self):
        searches = [{"query": name, "clicks": 1, "views": views, "place": place} for name, views, place in (
            ("högt upp", 900, 7.9), ("nästan", 50, 8.0), ("mest", 70, 20.0), ("för långt ner", 800, 20.1))]
        shown = [{"query": "mest", "page": f"{SITE}/{page}", "clicks": 0, "views": views} for page, views in (
            ("om", 10), ("tabell", 50), ("kontakt", 10))]
        assert [(row["query"], row["page"]) for row in google_numbers.almost_first(searches, shown)] == [
            ("mest", "tabell"), ("nästan", None)]

    @pytest.mark.parametrize("now, before, expected", [
        (123, 100, ("Upp 23\N{NO-BREAK SPACE}%", "up")), (80, 100, ("Ner 20\N{NO-BREAK SPACE}%", "down")),
        (1003, 1000, ("Samma som förut", "")), (5, 0, ("", "")), (0, 5, ("Ner 100\N{NO-BREAK SPACE}%", "down")), (0, 0, ("", "")),
    ])
    def test_how_a_number_has_changed(self, now, before, expected):
        assert google_numbers.change(now, before) == expected

    def test_figures_for_searches(self):
        days = [{"date": "2027-04-07", "clicks": 30, "views": 1000, "place": 12.4},
                {"date": "2027-03-11", "clicks": 20, "views": 1000, "place": 10.4},
                {"date": "2027-03-10", "clicks": 25, "views": 500, "place": 9.9}]
        assert [figure[1:] for figure in google_numbers.figures_for_searches({"last": LAST, "days": days})] == [
            ("50", "Upp 100\N{NO-BREAK SPACE}%", "up"), ("2\N{NO-BREAK SPACE}000", "Upp 300\N{NO-BREAK SPACE}%", "up"),
            ("2,5\N{NO-BREAK SPACE}%", "Var 5,0\N{NO-BREAK SPACE}%", "down"), ("11,4", "1,5 platser sämre", "down")]
        assert [figure[1:] for figure in google_numbers.figures_for_searches({"last": LAST, "days": days[:2]})] == [
            ("50", "", ""), ("2\N{NO-BREAK SPACE}000", "", ""), ("2,5\N{NO-BREAK SPACE}%", "", ""), ("11,4", "", "")]
        assert [figure[1:] for figure in google_numbers.figures_for_searches({"last": LAST, "days": []})] == [
            ("0", "", ""), ("0", "", "")]


# --- What happens every morning ---

def look_for(google, *searches, day=LAST):
    google.searches += [(day, *search) for search in searches]


@pytest.fixture
def saved(call, db):
    """What is in one of the collections"""
    return lambda name="google": {each["_id"]: each for each in call(lambda: db[name].find({}).to_list())}


@pytest.fixture
def state(call, db):
    return lambda: call(automation.get_state, db, automation.JOBS["google"])


class TestEveryMorning:
    PAGES = [f"{SITE}/lag/{name}" for name in ("umea-ff", "lindo-ff", "aik")]

    def test_without_a_key(self, run, saved, clock):
        """It is nothing wrong, so it does not have to be in the list of runs"""
        result = run("google")
        assert (result["status"], result["summary"]) == ("ok", "Google är inte kopplat än. Nyckeln saknas i Vercel.")
        assert saved() == saved("runs") == {}

    def test_everything(self, run, google, saved, state, clock):
        look_for(google, ("umeå ff", f"{SITE}/lag/umea-ff", 12, 100, 3.0), ("division 2 tabell", f"{SITE}/tabell", 1, 900, 12.0))
        look_for(google, ("umeå ff", "https://www.fotbollsliv.com/lag/umea-ff", 3, 100, 5.0), day="2027-03-11")
        look_for(google, ("umeå ff", f"{SITE}/lag/umea-ff", 10, 100, 4.0), day="2027-03-10")
        look_for(google, ("ännu inte räknat", f"{SITE}/", 99, 99, 1.0), day="2027-04-08")
        google.reports = {("", "2027-03-11"): [[1204, 1712, 4966, 102.4]], ("", "2027-02-11"): [[1011, 1398, 3880, 96.1]],
                          "deviceCategory": [["mobile", 1300], ["desktop", 412]], "eventName": [["share", 41]],
                          "pagePath": [["/lag/umea-ff", 214]], "region": [["Skane County", 187]],
                          "sessionDefaultChannelGroup": [["Organic Search", 893]]}
        pages = len(sharing.every_page())
        result = run("google")
        assert result["summary"] == f"{pages} av {pages} sidor finns i Google. 16 klick och 1\N{NO-BREAK SPACE}204 besökare på 28 dagar."
        assert (result["status"], result["details"]) == ("ok", [])

        found = saved()
        assert [day["date"] for day in found["sok"]["days"]] == ["2027-03-10", "2027-03-11", LAST]
        assert found["sok"]["searches"] == [{"query": "umeå ff", "clicks": 15, "views": 200, "place": 4.0},
                                            {"query": "division 2 tabell", "clicks": 1, "views": 900, "place": 12.0}]
        assert found["sok"]["pages"][0] == {"page": "lag/umea-ff", "clicks": 15, "views": 200, "place": 4.0}
        assert [(row["query"], row["page"]) for row in found["sok"]["almost"]] == [("division 2 tabell", "tabell")]
        assert (found["besok"]["now"], found["besok"]["before"]) == ([1204, 1712, 4966, 102.4], [1011, 1398, 3880, 96.1])
        assert found["besok"]["ways"] == [["Organic Search", 893]]
        assert found["lista"] == {"_id": "lista", "found": None}
        assert (state()["site"], state()["property"], state()["closed"]) == ("sc-domain:fotbollsliv.com", "123456789", {})
        assert (state()["measuring_ids"], google_numbers.is_connected(state())) == (["G-YF6Y4F8S4R"], True)

    def test_what_analytics_is_asked_about(self, run, google):
        """Only our own events, the pages of teams and the counties in Sweden"""
        run("google")
        asked = {request["dimensions"][0]["name"]: request.get("dimensionFilter", {}).get("filter")
                 for part, what in google.asked if part == "visits" for request in what["requests"] if "dimensions" in request}
        assert asked == {
            "sessionDefaultChannelGroup": None, "deviceCategory": None,
            "eventName": {"fieldName": "eventName", "inListFilter": {"values": list(google_numbers.EVENTS)}},
            "pagePath": {"fieldName": "pagePath", "stringFilter": {"matchType": "BEGINS_WITH", "value": "/lag/"}},
            "region": {"fieldName": "countryId", "stringFilter": {"matchType": "EXACT", "value": "SE"}},
        }

    def test_the_site_counts_the_same_things(self):
        """The site tells Analytics what somebody does, and the panel shows what it has a name for"""
        site = Path(__file__).parents[2] / "frontend"
        code = [file.read_text("utf-8") for part in ("app", "components", "lib") for file in (site / part).rglob("*.ts*")]
        assert set(re.findall(r"tellGoogle\('(\w+)'", "\n".join(code))) == set(google_numbers.EVENTS)

    def test_a_yes_is_only_for_counting(self):
        """The page about personal data says that Google counts the visits, and nothing about ads"""
        code = (Path(__file__).parents[2] / "frontend/lib/consent.ts").read_text("utf-8")
        said_first = code[:code.index("google('config'")]
        assert dict(re.findall(r"(\w+): '(granted|denied)'", said_first)) == {
            "analytics_storage": "granted", "ad_storage": "denied", "ad_user_data": "denied",
            "ad_personalization": "denied"}

    def test_every_page_once_a_day(self, run, google, clock):
        pages = len(sharing.every_page())
        run("google")
        assert google.count("page") == pages
        run("google")
        assert google.count("page") == pages
        clock.shift(timedelta(hours=22))
        run("google")
        assert google.count("page") == 2 * pages
        assert {what["inspectionUrl"] for part, what in google.asked if part == "page"} == {
            f"{SITE}/{page}" for page in sharing.every_page()}

    def test_a_page_disappears_and_comes_back(self, run, google, saved, clock):
        umea, lindo, aik = self.PAGES
        read = {"verdict": "NEUTRAL", "lastCrawlTime": "2027-04-01T08:00:00Z"}
        google.pages = {lindo: read, aik: {"verdict": "NEUTRAL", "lastCrawlTime": None}}
        run("google")
        page = saved("google_pages")
        assert (page["lag/umea-ff"]["is_in"], page["lag/umea-ff"]["gone_at"], page["lag/umea-ff"]["why"]) == (True, None, "")
        assert [(page[f"lag/{name}"]["is_in"], page[f"lag/{name}"]["gone_at"], page[f"lag/{name}"]["why"])
                for name in ("lindo-ff", "aik")] == [(False, None, "refused"), (False, None, "unread")]

        clock.shift(timedelta(days=1))
        google.pages[umea] = read
        result = run("google")
        assert result["details"] == ["Umeå FF har försvunnit ur Google"]
        gone = saved("google_pages")["lag/umea-ff"]
        assert (gone["is_in"], gone["gone_at"], gone["is_seen"]) == (False, datetime(2027, 4, 11, 3, 30, tzinfo=UTC), False)
        clock.shift(timedelta(days=1))
        assert run("google")["details"] == []  # It was gone yesterday too
        assert saved("google_pages")["lag/umea-ff"]["gone_at"] == datetime(2027, 4, 11, 3, 30, tzinfo=UTC)

        google.pages = {}
        clock.shift(timedelta(days=1))
        run("google")
        assert saved("google_pages")["lag/umea-ff"]["gone_at"] is None
        weeks = saved("google_weeks")
        pages = len(sharing.every_page())
        assert [(weeks[day]["there"], weeks[day]["of"]) for day in ("2027-04-05", "2027-04-12")] == [
            (pages - 3, pages), (pages, pages)]

    def test_a_page_that_we_have_removed(self, run, google, saved, clock, monkeypatch):
        run("google")
        monkeypatch.setattr(sharing, "PAGES", ["", "tabell"])
        run("google")
        assert "om" not in saved("google_pages") and "tabell" in saved("google_pages")

    def test_one_page_without_an_answer(self, run, google, saved, clock):
        """It is as it was, and is asked about again the next time"""
        run("google")
        clock.shift(timedelta(days=1))
        slow = lambda what: httpx.ReadTimeout("slow") if what["inspectionUrl"] == self.PAGES[0] else None
        google.problems["page"] = slow
        assert run("google")["status"] == "ok"
        assert saved("google_pages")["lag/umea-ff"]["checked_at"] == datetime(2027, 4, 10, 3, 30, tzinfo=UTC)
        assert saved("google_pages")["lag/umea-ff"]["is_in"]
        google.problems, asked = {}, google.count("page")
        run("google")
        assert google.count("page") == asked + 1

    def test_google_does_not_answer_about_the_pages(self, run, google, saved, clock):
        """Then it stops asking. The rest has been saved."""
        google.problems["page"] = httpx.Response(429, json={"error": {"code": 429, "message": "Stop"}})
        result = run("google")
        assert result["status"] == "failed"
        assert result["summary"].startswith("Google har svarat på så många frågor som vi får ställa just nu. 0 av ")
        assert google.count("page") < google_numbers.A_FEW + google_numbers.AT_ONCE
        assert "sok" in saved() and "besok" in saved()

    def test_the_site_for_tests(self, run, google, saved, monkeypatch, clock):
        """Its pages are not in Google, but what people looked for on the old site is"""
        monkeypatch.setattr(google_numbers, "SITE_URL", "https://fotbollsliv.vercel.app")
        look_for(google, ("kosta if", f"{SITE}/lag/kosta-if-div4", 12, 100, 3.0))
        assert run("google")["summary"] == "12 klick och 0 besökare på 28 dagar."
        assert google.count("page") == 0 and saved("google_pages") == {}
        assert saved()["sok"]["pages"][0]["page"] == "lag/kosta-if-div4"

    def test_not_done_in_time(self, google, tick, monkeypatch, saved, clock):
        """It goes on ten minutes later, and then waits until tomorrow"""
        seconds = iter([0, *[1] * 30, *[100] * 100])
        with monkeypatch.context() as patch:
            patch.setattr(google_numbers, "time", SimpleNamespace(monotonic=lambda: next(seconds)))
            assert tick(hours=1)["google"] == "ok"
        assert len(saved("google_pages")) == 30 and saved("google_weeks").keys() == {"2027-04-05"}
        assert tick(minutes=10)["google"] == "ok"
        assert len(saved("google_pages")) == len(sharing.every_page()) == google.count("page")
        assert "google" not in tick(minutes=10)
        assert tick(days=1)["google"] == "ok"


class TestEveryWeek:

    def test_what_google_forgets(self, run, google, saved, clock):
        """Every week that has ended is saved once. Google does not have the ones that are older than 16 months."""
        look_for(google, ("umeå ff", f"{SITE}/lag/umea-ff", 12, 100, 3.04), day="2026-10-05")
        look_for(google, ("skytteligan", f"{SITE}/skytteliga", 2, 50, 7.0), ("tabellen", f"{SITE}/tabell", 5, 60, 1.0), day="2026-10-11")
        look_for(google, ("för ny", f"{SITE}/", 1, 1, 1.0), day="2027-04-05")
        run("google")
        weeks = {day: week for day, week in saved("google_weeks").items() if "searches" in week}
        assert (len(weeks), min(weeks), max(weeks)) == (google_numbers.WEEKS, "2025-12-15", "2027-03-29")
        assert all(date.fromisoformat(day).weekday() == 0 for day in weeks)
        assert weeks["2026-10-05"] == {
            "_id": "2026-10-05", "searches": [["umeå ff", 12, 100, 3.0], ["tabellen", 5, 60, 1.0], ["skytteligan", 2, 50, 7.0]],
            "pages": [["lag/umea-ff", 12, 100, 3.0], ["tabell", 5, 60, 1.0], ["skytteliga", 2, 50, 7.0]]}
        assert weeks["2027-03-29"]["searches"] == []

        asked, google.not_done = google.count("rows"), "2027-04-12"
        clock.shift(timedelta(days=4))
        run("google")
        assert google.count("rows") == asked + 5 + 2  # The latest period, and one more week
        assert saved("google_weeks")["2027-04-05"]["searches"] == [["för ny", 1, 1, 1.0]]
        assert "there" in saved("google_weeks")["2027-04-05"]

    def test_they_are_in_the_backup(self, run, google, call, db):
        look_for(google, ("umeå ff", f"{SITE}/lag/umea-ff", 12, 100, 3.0), day="2026-10-05")
        run("google")
        backup = json.loads(call(automation.write_backup, db))
        week = next(week for week in backup["google_weeks"] if week["_id"] == "2026-10-05")
        assert week["searches"] == [["umeå ff", 12, 100, 3.0]]


class TestNotLetIn:

    def test_only_search_console(self, run, google, saved, state, clock):
        """One of them works although somebody has to do something about the other"""
        google.problems["visits"] = httpx.Response(403, json=NOT_LET_IN)
        result = run("google")
        assert result["status"] == "ok" and result["summary"].endswith("sidor finns i Google. 0 klick på 28 dagar.")
        assert state()["closed"] == {"visits": {
            "text": "Kontot är inte tillagt i Analytics än, eller så är egendomens nummer fel.", "url": ""}}
        assert (state()["site"], "property" in state(), "besok" in saved()) == ("sc-domain:fotbollsliv.com", False, False)
        assert not google_numbers.is_connected(state())

    def test_only_analytics(self, run, google, saved, state, clock):
        google.sites, google.reports = {}, {"": [[12, 20, 60, 30.0]]}
        assert run("google")["summary"] == "12 besökare på 28 dagar."
        assert list(state()["closed"]) == ["search"] and set(saved()) == {"besok"}

    def test_none_of_them(self, run, google, state, saved, clock):
        google.sites, google.problems["visits"] = {}, httpx.Response(403, json=NOT_LET_IN)
        assert run("google")["summary"] == "Google släpper inte in panelen än."
        assert set(state()["closed"]) == {"search", "visits"} and saved("runs") == {}

    def test_a_key_that_somebody_has_removed(self, run, google, state, clock):
        """What worked before is remembered"""
        run("google")
        google.problems["token"] = httpx.Response(400, json={"error": "invalid_grant"})
        assert run("google")["status"] == "ok"
        assert list(state()["closed"]) == ["key"] and state()["site"]
        assert not google_numbers.is_connected(state())
        google.problems = {}
        run("google")
        assert google_numbers.is_connected(state())

    def test_google_is_down(self, tick, google, state, clock):
        """It tries again every hour, a few times"""
        tick(minutes=50)
        google.problems["token"] = httpx.ConnectError("down")
        assert tick(days=1)["google"] == "failed"
        assert state()["last_run"]["summary"] == "Google svarar inte just nu."
        assert (state()["site"], state()["closed"]) == ("sc-domain:fotbollsliv.com", {})
        assert "google" not in tick(minutes=50) and tick(minutes=10)["google"] == "failed"

    def test_one_part_is_down(self, run, google, saved, clock):
        google.problems["visits"], google.reports = httpx.Response(503), {}
        result = run("google")
        assert result["status"] == "failed" and result["summary"].startswith("Google svarar inte just nu. ")
        assert "sok" in saved()

    def test_more_may_be_turned_off(self, run, google, state, clock):
        """The panel can do without the name of the property"""
        google.problems["streams"] = httpx.Response(403, json=NOT_LET_IN)
        assert run("google")["status"] == "ok"
        assert state()["measuring_ids"] is None and google_numbers.is_connected(state())


# --- The panel ---

class TestPanel:

    @pytest.fixture
    def full(self, google, run):
        """A morning when there is something on every page"""
        look_for(google, *((f"sökning {n}", f"{SITE}/lag/umea-ff", 20 - n, 100, 3.0) for n in range(14)))
        look_for(google, ("division 2 tabell", f"{SITE}/tabell", 1, 900, 12.0), ("<b>kosta</b>", f"{SITE}/lag/kosta-if-div4", 9, 90, 2.0),
                 ("hif", f"{SITE}/lag/helsingborgs-if-superettan", 8, 90, 2.0), ("ai", f"{SITE}/blogg/ai-report-1", 7, 90, 2.0),
                 ("gammalt", f"{SITE}/lagen", 6, 90, 2.0), ("tabell", f"{SITE}/maratontabell", 5, 90, 2.0), day="2027-04-03")
        look_for(google, ("umeå ff", f"{SITE}/lag/umea-ff", 10, 100, 4.0), day="2027-03-01")
        google.sitemaps = [{"path": f"{SITE}/sitemap.xml", "lastDownloaded": "2027-04-09T01:12:00Z", "errors": "0", "warnings": "0",
                            "contents": [{"type": "web", "submitted": "171"}]}]
        google.reports = {
            ("", "2027-03-11"): [[1204, 1712, 4966, 102.4]], ("", "2027-02-11"): [[1011, 1398, 3880, 96.1]],
            "deviceCategory": [["mobile", 1335], ["desktop", 325], ["tablet", 51], ["smart tv", 1]],
            "eventName": [["select_content", 2310], ["share", 1]],
            "pagePath": [["/lag/umea-ff", 200], ["/lag/umea-ff-div2-norrland", 14], ["/lag/lindo-ff", 1], ["/lag/kosta-if", 900]],
            "region": [["Vastra Gotaland County", 312], ["(not set)", 300], ["Stockholm County", 268]],
            "sessionDefaultChannelGroup": [["Organic Search", 893], ["Organic Social", 200], ["Organic Video", 57],
                                           ["Unassigned", 500], ["Direct", 62]],
        }
        google.pages = {
            f"{SITE}/lag/aik": {"verdict": "NEUTRAL", "lastCrawlTime": None},
            f"{SITE}/om": {"verdict": "NEUTRAL", "lastCrawlTime": "2027-04-01T08:00:00Z"},
        }
        run("google")
        return google

    def test_searches(self, owner, full):
        page = owner.get("/admin/google")
        words = text(page)
        assert "Så hittar folk sajten på Google. 28 dagar till och med 7 april, jämfört med de 28 dagarna före." in words
        assert "klick från Google Upp" in words and "Flest klick: onsdag 7 april, 189 klick" in words
        assert "Onsdag 7 april 189 1 400" in words and "Tisdag 6 april 0 0" in words
        assert page.text.count("<g data-day=") == 28 and page.text.count('class="bar"') == 2
        assert "sökning 0 20 100 3,0 sökning 1 19 100 3,0" in words and "Visa alla 20" in words
        assert "&lt;b&gt;kosta&lt;/b&gt;" in page.text and "<b>kosta</b>" not in page.text
        assert "Umeå FF 189 1 400 3,0" in words and "/lag/kosta-if-div4 9 90 2,0" in words
        assert "Nästan på första sidan" in words and "division 2 tabell Tabellen Tabellen 900 12,0" in words
        assert "style=" not in re.search(r"<main.*</main>", page.text, re.DOTALL)[0]

    def test_visits(self, owner, full):
        words = text(owner.get("/admin/google/besok"))
        assert "besökare Upp 19 % 1 204" in words and "6 sekunder längre 102" in words
        assert "Umeå FF 214 visningar Lindö FF 1 visning Så hittar" in words  # The old address leads to the same team
        assert re.search("Sökmotorer 893 besök 52 % Sociala medier 257 besök 15 % Direkt till adressen 62 besök 4 % "
                         "Övrigt 500 besök 29 %", words)
        assert "Öppnar ett lag 2 310 gånger Delar en sida 1 gång" in words
        assert "Telefon 78 % Dator 19 % Surfplatta 3 % Övrigt 0 %" in words
        assert "Vanligaste länen Västra Götaland 312 besök Stockholm 268 besök" in words and "not set" not in words

    def test_pages(self, owner, full):
        pages = len(sharing.every_page())
        page = owner.get("/admin/google/sidor")
        words = text(page)
        assert "Google frågas varje morgon om alla sidor. Senast i dag 05.30." in words
        assert f"{pages - 2} av {pages} sidor finns i Google" in words and "har försvunnit" not in words
        assert "Allsvenskan 15 av 16" in words and "Ettan 32 av 32" in words and "Senast 2025 " in words
        assert '<i class="out" title="AIK" data-text="väntar på att Google ska läsa sidan">' in page.text
        assert page.text.count('<i class="out"') == 1
        assert page.text.count('data-text="finns i Google"') == pages - len(sharing.PAGES) - len(groups.every_page()) - 1
        assert "En sida väntar" in words and "En sida är inte med" in words
        assert "Så räknar vi Google har läst sidan men valt att inte ha med den just nu." in words
        assert "/lag/kosta-if-div4 9 klick Laget har ingen sida än" in words
        assert "/lag/helsingborgs-if-superettan 8 klick Skickas till Helsingborgs IF" in words
        assert "/blogg/ai-report-1 7 klick Inlägget är inte inlagt än" in words
        assert "/lagen 6 klick Sidan finns inte längre" in words and "/maratontabell 5 klick Skickas till Tabellen" in words
        assert "171 sidor Hämtad i går 03.12 Inga fel" in words
        assert "v. 14" in words

    def test_pages_that_have_disappeared(self, owner, full, tick, todos, known):
        """It is a line in the list of what to do until somebody has seen it"""
        tick(days=1)
        before = todos()
        full.pages |= {f"{SITE}/lag/{name}": {"verdict": "NEUTRAL"} for name in ("umea-ff", "lindo-ff")}
        tick(days=1)
        assert todos() == [*before, ("/admin/google/sidor#saknas", "Två sidor har försvunnit ur Google", "Google")]
        assert re.search("(Lindö FF och Umeå FF|Umeå FF och Lindö FF) fanns där tidigare.", text(owner.get("/admin")))
        assert "Två har försvunnit" in text(owner.get("/admin"))
        page = owner.get("/admin/google/sidor")
        assert "Två sidor har försvunnit" in text(page)
        assert "Umeå FF Försvann i dag. Google har läst sidan men valt att inte ha med den just nu." in text(page)
        assert 'href="https://search.google.com/search-console/inspect?id=https://fotbollsliv.com/lag/umea-ff"' in page.text

        page = owner.post("/admin/google/sidor/sett")
        assert "Klart. Sidorna står längre ner tills de är tillbaka." in text(page)
        assert "sidor har försvunnit" not in text(page) and "Tre sidor är inte med" in text(page)
        assert todos() == before
        tick(days=1)
        assert todos() == before  # Nobody has to see it again

    def test_the_start_page(self, owner, full):
        words, pages = text(owner.get("/admin")), len(sharing.every_page())
        assert "Så går det på Google Se mer De senaste fyra veckorna, jämfört med de fyra före." in words
        assert f"besökare Upp 19 % 1 204 av {pages} sidor finns i Google {pages - 2}" in words

    def test_before_the_domain_has_moved(self, owner, google, run, monkeypatch):
        monkeypatch.setattr(google_numbers, "SITE_URL", "https://fotbollsliv.vercel.app")
        look_for(google, ("kosta if", f"{SITE}/lag/kosta-if-div4", 12, 100, 3.0))
        run("google")
        words = text(owner.get("/admin/google/sidor"))
        assert "Sajten är inte flyttad än" in words and "/lag/kosta-if-div4 12 klick Laget har ingen sida än" in words
        assert "Listan till Google" not in words and "Vecka för vecka" not in words
        assert "Inga besök under perioden" in text(owner.get("/admin/google/besok"))
        assert "sidor finns i Google" not in text(owner.get("/admin"))

    def test_nobody_has_clicked(self, owner, google, run):
        look_for(google, ("fotboll", f"{SITE}/", 0, 100, 30.0))
        run("google")
        words = text(owner.get("/admin/google"))
        assert "Ingen har klickat sig hit från Google under perioden." in words and "fotboll 0 100 30,0" in words

    @pytest.mark.parametrize("sitemap, words", [
        ({}, "Google hittar listan ändå. Lägger du till den i Search Console ser du här när den hämtades. Lägg till"),
        ({"path": f"{SITE}/sitemap.xml"}, "Google har inte hämtat den än Väntar"),
        ({"path": f"{SITE}/sitemap.xml", "lastDownloaded": "2027-04-10T01:00:00Z", "errors": "2"}, "Hämtad i dag 03.00 2 fel"),
    ])
    def test_the_list_of_our_pages(self, owner, google, run, sitemap, words):
        google.sitemaps = [sitemap] if sitemap else []
        run("google")
        assert words in text(owner.get("/admin/google/sidor"))

    def test_only_one_of_them(self, owner, google, run):
        google.sites = {}
        run("google")
        assert "Search Console är inte kopplat än" in text(owner.get("/admin/google"))
        google.sites, google.problems["visits"] = {"sc-domain:fotbollsliv.com": "siteOwner"}, httpx.Response(403, json=NOT_LET_IN)
        run("google")
        words = text(owner.get("/admin/google/besok"))
        assert "Kontot är inte tillagt i Analytics än, eller så är egendomens nummer fel. Siffrorna är de senaste som panelen fick." in words


class TestConnect:
    HERE = "/admin/google/koppla"

    def save(self, owner, number="123456789"):
        return owner.post(self.HERE, data={"property": number})

    @pytest.fixture
    def key(self, google, call, db):
        """The key is in Vercel, and nothing else is done"""
        google.sites, google.problems["visits"] = {}, httpx.Response(403, json=NOT_LET_IN)
        call(db["settings"].update_one, {"_id": "site"}, {"$unset": {"google_property": ""}})
        return google

    def test_without_a_key(self, owner):
        """All ways lead to the steps"""
        page = owner.get("/admin/google")
        words = text(page)
        assert page.url.path == self.HERE
        assert "Gör en nyckel hos Google Väntar på dig" in words and "Spara nyckeln i Vercel Väntar på dig" in words
        assert "Adressen står här när nyckeln är sparad." in words and "Till siffrorna" not in words
        assert "Sparat. Nu saknas bara nyckeln i Vercel." in text(self.save(owner))
        assert form_on(owner.get(self.HERE)) == {"property": "123456789"}

    def test_step_by_step(self, owner, key, call, db):
        words = text(owner.get(self.HERE))
        assert "Gör en nyckel hos Google Klart" in words and "Spara nyckeln i Vercel Klart" in words
        assert "Create service account" not in words and FakeGoogle.ACCOUNT in words
        assert "Search Console Väntar på dig" in words and "Analytics Väntar på dig" in words

        words = text(self.save(owner))
        assert words.startswith("Sparat. Två steg är kvar.")
        assert "Kontot är inte tillagt för fotbollsliv.com i Search Console än." in words
        assert "Kontot är inte tillagt i Analytics än, eller så är egendomens nummer fel." in words

        key.sites = {"sc-domain:fotbollsliv.com": "siteRestrictedUser"}
        words = text(self.save(owner))
        assert words.startswith("Sparat. Ett steg är kvar.") and "Search Console Klart" in words
        assert "Analytics Väntar på dig" in words

        key.problems = {}
        page = self.save(owner)
        assert page.url.path == "/admin/google"
        assert text(page).startswith("Google är kopplat. Historiken fylls på inom en halvtimme.")
        assert key.count("page") == 0  # Nobody has to wait for them
        words = text(owner.get(self.HERE))
        assert "Analytics Klart" in words and "Till siffrorna" in words and "Allt är kopplat" in words
        assert "Google Analytics: egendom 123456789" in text(owner.get("/admin/logg"))

    def test_the_automation_takes_the_rest(self, owner, google, tick, clock):
        """At the next tick, and not tomorrow"""
        tick(hours=1)
        asked = google.count("page")
        clock.shift(timedelta(hours=22))
        self.save(owner)
        assert google.count("page") == asked
        assert tick(minutes=10)["google"] == "ok" and google.count("page") > asked

    @pytest.mark.parametrize("number, is_right", [
        ("123456789", True), (" 123456789 ", True), ("properties/123456789", True), ("", True),
        ("G-YF6Y4F8S4R", False), ("12", False), ("123456789; x", False), ("١٢٣٤٥٦٧", False),
    ])
    def test_the_number(self, owner, number, is_right, call, db):
        words = text(self.save(owner, number))
        assert ("Egendomens nummer är bara siffror." in words) is not is_right
        saved = (call(db["settings"].find_one, {"_id": "site"}) or {}).get("google_property", "")
        assert saved == ("123456789" if is_right and number else "")

    def test_a_key_that_is_not_whole(self, owner, monkeypatch):
        monkeypatch.setattr(google_api, "GOOGLE_SERVICE_ACCOUNT_JSON", "hemligt")
        words = text(owner.get(self.HERE))
        assert "Gör en nyckel hos Google Klart" in words and "Spara nyckeln i Vercel Fungerar inte" in words
        assert "Nyckeln i Vercel går inte att läsa (7 tecken" in words and "hemligt" not in words

    def test_a_key_that_google_does_not_know(self, owner, google, run):
        google.problems["token"] = httpx.Response(400, json={"error": "invalid_grant"})
        run("google")
        words = text(owner.get(self.HERE))
        assert "Spara nyckeln i Vercel Fungerar inte" in words and "Google känner inte igen nyckeln." in words

    def test_something_is_turned_off_at_google(self, owner, google):
        google.problems["visits"] = httpx.Response(403, json={
            "error": {"code": 403, "message": "Off", "details": [{"reason": "SERVICE_DISABLED"}]}})
        page = self.save(owner)
        assert "Google Analytics Data API är inte påslaget i Google-projektet. Slå på det hos Google" in text(page)
        assert 'href="https://console.cloud.google.com/apis/library/analyticsdata.googleapis.com"' in page.text

    def test_google_is_down(self, owner, google):
        google.problems["token"] = httpx.ConnectError("down")
        assert text(self.save(owner)).startswith("Sparat, men google svarar inte just nu. Försök igen om en stund.")

    def test_another_measuring_id(self, owner, google, run, call, db):
        """Then the visits are counted somewhere else"""
        google.streams = ["G-ANNAN"]
        run("google")
        words = text(owner.get(self.HERE))
        assert "Sajten räknar besöken med G-YF6Y4F8S4R, men egendomen har G-ANNAN. Byt mät-id" in words
        titles = [todo.title for todo in call(admin.find_todos, db)]
        assert "Besöken räknas på fel ställe i Analytics" in titles

    def test_an_editor(self, log_in, google, run):
        """Can see how it is, but the number is a setting"""
        run("google")
        editor = log_in(EDITOR, "Edda", "editor")
        words = text(editor.get(self.HERE))
        assert "Bara ägaren kan skriva in egendomens nummer." in words and "Spara och kontrollera" not in words
        assert self.save(editor).status_code == 403
        assert editor.get("/admin/google").status_code == 200


class TestTodo:

    @pytest.fixture(autouse=True)
    def connected_to_google(self):
        """As it is, and not as in test_admin.py"""

    def titles(self, call, db):
        return [(todo.title, todo.url) for todo in call(admin.find_todos, db) if todo.area == "Google"]

    def test_until_it_is_connected(self, owner, call, db):
        assert self.titles(call, db) == [("Google är inte kopplat än", "/admin/google/koppla")]
        assert re.search("Google Nästa gång|Google Körs snart", text(owner.get("/admin")))
        assert "Inte kopplad än" in text(owner.get("/admin/automationer"))

    def test_connected(self, owner, google, run, call, db):
        run("google")
        assert self.titles(call, db) == []
        assert "Google Varje dag kl. 06.10 Klart i dag 05.30" in text(owner.get("/admin/automationer"))

    def test_it_worked_before(self, owner, google, run, call, db):
        run("google")
        google.sites = {}
        run("google")
        assert self.titles(call, db) == [("Google släpper inte in panelen", "/admin/google/koppla")]
        assert "Kontot är inte tillagt för fotbollsliv.com i Search Console än." in text(owner.get("/admin"))
        words = text(owner.get("/admin/google/koppla"))
        assert "Search Console Fungerar inte" in words and "Analytics Klart" in words

    def test_only_one_of_them_is_done(self, owner, google, run, call, db):
        """It has not stopped working, since it is not done"""
        google.problems["visits"] = httpx.Response(403, json=NOT_LET_IN)
        run("google")
        assert self.titles(call, db) == [("Google är inte kopplat än", "/admin/google/koppla")]

    def test_somebody_has_turned_it_off(self, owner, call, db):
        owner.post("/admin/automationer/google/av")
        assert self.titles(call, db) == []
