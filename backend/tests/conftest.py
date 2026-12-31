"""
The tests run the API in-process on the real season files, but against fake news sites and a fake Expo, so they never
touch the network.

The database is an imitation of MongoDB in memory. To run the same tests against a real MongoDB:
    TEST_MONGO_URL=mongodb://localhost:27017 pytest
"""
import base64
import copy
import json
import os
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, unquote

# Before server is imported, so that a developer's own .env is never used in the tests
os.environ.update(
    MONGO_URL="", MONGODB_URI="", DB_NAME="", CRON_SECRET="test-secret", ADMIN_SETUP_CODE="test-code", CORS_ORIGINS="",
    BUFFER_API_KEY="", GOOGLE_SERVICE_ACCOUNT_JSON="",
)

import httpx
import mongomock
import pytest
import time_machine
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient, MongoClient

import automation
import buffer
import content
import google_api
import google_numbers
import import_season
import news
import season_change
import server
import social_queue
from database import find_db

PLAYED_SEASON = 2026
NEW_SEASON = PLAYED_SEASON + 1  # Has the same teams, but no matches have been played yet
LAST_SEASON = import_season.LAST_SEASON  # As it is on the site

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{name}</title>
<item>
  <title>{name}: &#8220;Vi är bäst i allsvenskan&#8221;</title>
  <link>https://example.com/{name}</link>
  <pubDate>Sun, 27 Dec 2026 {hour}:00:00 +0100</pubDate>
  <guid isPermaLink="false">https://example.com/?p={hour}</guid>
  <description>{description}</description>
</item>
</channel></rss>"""


class FakeNetwork(httpx.AsyncBaseTransport):
    """Receives everything the server sends out"""

    def __init__(self):
        self.feeds = {  # Host -> text, or an exception or a response to give instead
            "fotbolldirekt.se": FEED.format(
                name="FD", hour=10, description='<![CDATA[<p>Mål &amp; assist [&#8230;]</p>\n<p>The post '
                '<a href="https://example.com/FD">Vi är bäst</a> appeared first on <a>FotbollDirekt</a>.</p>]]>'),
            "bollsvenskan.se": FEED.format(name="BS", hour=12, description=""),
            "www.svt.se": FEED.format(name="SVT", hour=11, description="Ren text"),
        }
        self.feed_calls = 0
        self.wikipedia = {}  # (Division, year) -> the page, or a response. The others do not exist.
        self.wikipedia_calls = 0
        self.articles = {}  # Title -> the text of an article about a team, or a response for all of them
        self.asked_articles = []  # The titles, for each time that somebody has asked for some
        self.expo_down = False
        self.uninstalled = set()  # Push tokens of phones that no longer have the app
        self.push_batches = []
        self.buffer = None  # Until somebody has connected Instagram and X
        self.google = None  # and Google

    async def handle_async_request(self, request):
        if request.url.host == "exp.host":
            if self.expo_down:
                raise httpx.ConnectError("Expo is down")
            batch = json.loads(await request.aread())
            self.push_batches.append(batch)
            return httpx.Response(200, json={"data": [self.ticket(message) for message in batch]})

        if request.url.host == "sv.wikipedia.org" and request.url.path == "/w/api.php":
            return self.find_articles(request.url.params["titles"].split("|"))

        if request.url.host == "sv.wikipedia.org":
            self.wikipedia_calls += 1
            pages = {import_season.page_url(*page): answer for page, answer in self.wikipedia.items()}
            answer = pages.get(str(request.url), httpx.Response(404))
            return answer if isinstance(answer, httpx.Response) else httpx.Response(200, text=answer)

        if self.buffer and request.url.host in ("api.buffer.com", "uploads.buffer.com"):
            return await self.buffer.answer(request)
        if self.google and request.url.host.endswith(".googleapis.com"):
            return await self.google.answer(request)

        assert request.url.host in self.feeds, f"Unexpected request to {request.url}"
        self.feed_calls += 1
        answer = self.feeds[request.url.host]
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, text=answer)

    def find_articles(self, titles):
        self.asked_articles.append(titles)
        if isinstance(self.articles, httpx.Response):
            return self.articles
        pages = [{"title": title, "revisions": [{"slots": {"main": {"content": self.articles[title]}}}]}
                 if title in self.articles else {"title": title, "missing": True} for title in titles]
        return httpx.Response(200, json={"query": {"pages": pages}})

    def ticket(self, message):
        if message["to"] in self.uninstalled:
            return {"status": "error", "message": "Not registered", "details": {"error": "DeviceNotRegistered"}}
        return {"status": "ok", "id": uuid.uuid4().hex}

    @property
    def pushes(self):
        return [message for batch in self.push_batches for message in batch]


class FakeBuffer:
    """Has an account on Instagram and one on X, and remembers what it gets"""

    def __init__(self):
        works = {"isDisconnected": False, "isLocked": False}
        self.instagram = {"id": "ig", "serviceId": "on-instagram", "name": "fotbollsliv", "service": "instagram",
                          "type": "business", **works}
        self.x = {"id": "x", "serviceId": "on-x", "name": "fotbollsliv_se", "service": "twitter", "type": "profile", **works}
        self.organizations = {"organization": [self.instagram, self.x]}
        self.asked, self.pictures, self.posts = [], [], []
        # Part -> what it says instead: a response, or an exception after it has done what it should. Or a function, for
        # something that happens at the same time.
        self.problems = {}

    async def answer(self, request):
        assert request.headers["authorization"] == "Bearer test-key"
        body = await request.aread()
        asked = {"query": "upload"} if request.url.host == "uploads.buffer.com" else json.loads(body)
        part = next(part for part in ("upload", "createPost", "posts", "channels", "account") if part in asked["query"])
        self.asked.append(part)
        problem = self.problems.get(part)
        if isinstance(problem, httpx.Response):
            return problem
        answer = getattr(self, f"answer_{part}")(body if part == "upload" else asked.get("variables"))
        if callable(problem):
            await problem()
        elif problem:
            raise problem
        return httpx.Response(200, json=answer)

    def answer_upload(self, picture):
        self.pictures.append(picture)
        return {"id": f"picture-{len(self.pictures)}", "status": "ready"}

    def answer_createPost(self, variables):
        self.posts.append({"id": f"post-{len(self.posts) + 1}", "status": "sent", "error": None, **variables["post"]})
        return {"data": {"createPost": {"__typename": "PostActionSuccess", "post": {"id": self.posts[-1]["id"]}}}}

    def answer_posts(self, variables):
        account, = variables["posts"]["filter"]["channelIds"]
        return {"data": {"posts": {"edges": [{"node": {
            "id": post["id"], "text": post["text"], "status": post["status"], "error": post["error"],
            "externalLink": f"https://example.com/{post['id']}", "metadata": post.get("metadata", {}).get("instagram"),
        }} for post in self.posts if post["channelId"] == account]}}}

    def answer_channels(self, variables):
        return {"data": {"channels": self.organizations[variables["id"]]}}

    def answer_account(self, variables):
        return {"data": {"account": {"organizations": [{"id": each} for each in self.organizations]}}}


class FakeGoogle:
    """Has the site in Search Console and in Analytics, and remembers what it is asked"""
    ACCOUNT = "panelen@example.iam.gserviceaccount.com"
    KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def __init__(self):
        self.sites = {"sc-domain:fotbollsliv.com": "siteRestrictedUser"}
        self.searches = []  # (Date, what somebody looked for, address, clicks, views, place)
        self.not_done = "2027-04-08"  # The first day that is still counted
        self.not_done_is_called = "firstIncompleteDate"
        self.sitemaps = []
        self.pages = {}  # Address -> what is said about it. The others are in Google.
        self.reports = {}  # (What makes a row of its own, the first day) -> rows. Without a day: for all of them.
        self.streams = ["G-YF6Y4F8S4R"]
        self.asked = []  # (Part, what)
        self.problems = {}  # Part -> what it says instead: a response, an exception, or a function that gives one of them

    @property
    def file(self) -> dict:
        """What Google gives to somebody who makes a key"""
        pem = self.KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()).decode()
        return {"type": "service_account", "private_key_id": "a1b2", "private_key": pem, "client_email": self.ACCOUNT}

    async def answer(self, request):
        path, body = unquote(request.url.path), await request.aread()
        part = next(part for part, is_it in {
            "token": path == "/token", "rows": path.endswith("/searchAnalytics/query"), "sitemaps": path.endswith("/sitemaps"),
            "sites": path.endswith("/sites"), "page": path.endswith("index:inspect"),
            "visits": path.endswith(":batchRunReports"), "streams": path.endswith("/dataStreams"),
        }.items() if is_it)
        what = json.loads(body) if body and part != "token" else body.decode()
        self.asked.append((part, what))
        if part != "token":
            assert request.headers["authorization"] == "Bearer test-token"
        problem = self.problems.get(part)
        problem = problem(what) if callable(problem) else problem
        if isinstance(problem, Exception):
            raise problem
        return problem or httpx.Response(200, json=getattr(self, f"answer_{part}")(what))

    def count(self, part) -> int:
        return sum(each == part for each, _ in self.asked)

    def answer_token(self, what):
        sent = {name: value for name, (value,) in parse_qs(what).items()}
        assert sent["grant_type"] == "urn:ietf:params:oauth:grant-type:jwt-bearer"
        signed, _, signature = sent["assertion"].rpartition(".")
        about, who, signature = (base64.urlsafe_b64decode(each + "==") for each in (*signed.split("."), signature))
        self.KEY.public_key().verify(signature, signed.encode(), PKCS1v15(), hashes.SHA256())
        who = json.loads(who)
        assert json.loads(about) == {"alg": "RS256", "typ": "JWT", "kid": "a1b2"}
        assert (who["iss"], who["aud"]) == (self.ACCOUNT, "https://oauth2.googleapis.com/token")
        assert who["iat"] <= time.time() < who["exp"] <= who["iat"] + 3600
        assert all(scope.endswith(".readonly") for scope in who["scope"].split())
        return {"access_token": "test-token", "expires_in": 3599, "token_type": "Bearer"}

    def answer_sites(self, what):
        return {"siteEntry": [{"siteUrl": url, "permissionLevel": level} for url, level in self.sites.items()]}

    def answer_rows(self, what):
        found = defaultdict(list)
        for date, query, page, *numbers in self.searches:
            if what["startDate"] <= date <= what["endDate"]:
                found[tuple({"date": date, "query": query, "page": page}[by] for by in what["dimensions"])].append(numbers)
        rows = [{"keys": list(keys), "clicks": float(sum(clicks for clicks, _, _ in each)),
                 "impressions": float(sum(views for _, views, _ in each)), "ctr": 0,
                 "position": sum(views * place for _, views, place in each) / sum(views for _, views, _ in each)}
                for keys, each in found.items()]
        rows.sort(key=(lambda row: row["keys"]) if what["dimensions"] == ["date"] else lambda row: -row["clicks"])
        answer = {"rows": rows[:what.get("rowLimit", 1000)]} if rows else {}  # That is how it is when there are none
        if what.get("dataState") == "all" and self.not_done and self.not_done <= what["endDate"]:
            answer["metadata"] = {self.not_done_is_called: self.not_done}
        return answer

    def answer_sitemaps(self, what):
        return {"sitemap": self.sitemaps} if self.sitemaps else {}

    def answer_page(self, what):
        address = what["inspectionUrl"]
        found = {"verdict": "PASS", "coverageState": "Skickad och indexerad", "lastCrawlTime": "2027-04-01T08:00:00Z",
                 "robotsTxtState": "ALLOWED", "indexingState": "INDEXING_ALLOWED", "pageFetchState": "SUCCESSFUL",
                 "googleCanonical": address, "userCanonical": address} | self.pages.get(address, {})
        return {"inspectionResult": {"inspectionResultLink": f"https://search.google.com/search-console/inspect?id={address}",
                                     "indexStatusResult": found}}

    def answer_visits(self, what):
        def report(question):
            by = question.get("dimensions", [{"name": ""}])[0]["name"]
            rows = self.reports.get((by, question["dateRanges"][0]["startDate"]), self.reports.get(by, []))
            return {"rows": [{"dimensionValues": [{"value": each} for each in row[:1 if by else 0]],
                              "metricValues": [{"value": str(each)} for each in row[1 if by else 0:]]} for row in rows]}
        assert len(what["requests"]) <= 5
        return {"reports": [report(question) for question in what["requests"]]}

    def answer_streams(self, what):
        return {"dataStreams": [*({"type": "WEB_DATA_STREAM", "webStreamData": {"measurementId": each}} for each in self.streams),
                                {"type": "ANDROID_APP_DATA_STREAM", "androidAppStreamData": {}}]}


class AsyncCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    def sort(self, *args):
        self.cursor.sort(*args)
        return self

    def limit(self, number):
        self.cursor.limit(number)
        return self

    async def to_list(self):
        return list(self.cursor)


class AsyncCollection:
    def __init__(self, collection):
        self.collection = collection

    def find(self, *args, **kwargs):
        return AsyncCursor(self.collection.find(*args, **kwargs))

    async def bulk_write(self, operations, ordered=True):
        """mongomock cannot take these from the version of PyMongo that we use"""
        class Result:
            upserted_count = sum(self.collection.update_one(op._filter, op._doc, op._upsert).upserted_id is not None
                                 for op in operations)
        return Result

    def __getattr__(self, name):
        method = getattr(self.collection, name)

        async def call(*args, **kwargs):
            return method(*args, **kwargs)
        return call


class AsyncDatabase:
    """mongomock with the interface of PyMongo's async driver"""

    def __init__(self, database):
        self.database = database

    def __getitem__(self, name):
        return AsyncCollection(self.database[name])


@pytest.fixture(scope="session")
def api_client():
    """Shared client. One session means one event loop, which the MongoDB driver requires."""
    with TestClient(server.app) as client:
        yield client


@pytest.fixture(autouse=True)
def network(monkeypatch):
    fake = FakeNetwork()
    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=fake, **kwargs))
    monkeypatch.setattr(import_season, "PAUSE", 0)
    monkeypatch.setattr(news, "_news", {})
    monkeypatch.setattr(news, "_news_cached_at", 0.0)
    return fake


@pytest.fixture
def new_buffer(network, monkeypatch):
    """Somebody has made a key, but not said which accounts to use"""
    monkeypatch.setattr(buffer, "BUFFER_API_KEY", "test-key")
    network.buffer = FakeBuffer()
    return network.buffer


@pytest.fixture
def fake_buffer(new_buffer, call, db):
    """The posts are sent to Instagram and X"""
    call(social_queue.check_accounts, db)
    call(social_queue.choose_accounts, db, {"instagram": "on-instagram", "x": "on-x"})
    return new_buffer


@pytest.fixture
def google(network, monkeypatch, call, db):
    """Somebody has let the panel in, and the site is the one that people find in Google"""
    network.google = FakeGoogle()
    monkeypatch.setattr(google_api, "GOOGLE_SERVICE_ACCOUNT_JSON", json.dumps(network.google.file))
    monkeypatch.setattr(google_numbers, "SITE_URL", "https://fotbollsliv.com")
    call(db["settings"].update_one, {"_id": "site"}, {"$set": {"google_property": "123456789"}}, True)
    call(content.refresh, db)
    return network.google


@pytest.fixture(autouse=True)
def seasons(monkeypatch):
    """The real seasons up to PLAYED_SEASON, and one that begins later in the spring. In the tests it has a source:
    Wikipedia."""
    results = {year: season for year, season in content.files.results.items() if year <= PLAYED_SEASON}
    nothing = {"wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0}
    teams = [team | nothing for team in results[PLAYED_SEASON]["teams"]]
    results[NEW_SEASON] = {"season": NEW_SEASON, "source": [], "teams": teams, "scorers": []}
    files = content.Content(copy.deepcopy(results))
    monkeypatch.setattr(content, "files", files)
    monkeypatch.setattr(content, "current", files)
    monkeypatch.setattr(content, "_checked_at", 0.0)
    monkeypatch.setattr(import_season, "LAST_SEASON", NEW_SEASON)
    days = {"first": f"{NEW_SEASON}-05-22", "last": f"{NEW_SEASON}-11-27", "source": "https://example.com/omgangar"}
    monkeypatch.setattr(season_change, "CALENDAR", {NEW_SEASON: dict.fromkeys(content.series_in(teams), days)})


@pytest.fixture
def going_on():
    """The last season is not over yet, so its numbers can change. On the site it is locked."""
    for state in content.SEASON_STATE:
        content.current.results[PLAYED_SEASON].pop(state, None)
    content.current.__post_init__()


@pytest.fixture
def no_source(monkeypatch):
    """There is nowhere to get the results of the new season from, as on the site"""
    monkeypatch.setattr(import_season, "LAST_SEASON", LAST_SEASON)


@pytest.fixture
def play():
    """Let a team win some matches"""
    def play_matches(team_id, season=NEW_SEASON, times=1):
        ids = content.current.seasons[season]["ids"]
        next(team for team in content.current.results[season]["teams"] if ids[team["team_name"]] == team_id)["wins"] += times
        content.current.__post_init__()
        return next(team for team in content.get_entries("teams", season) if team["team_id"] == team_id)
    return play_matches


@pytest.fixture(scope="session")
def mongo():
    url = os.environ.get("TEST_MONGO_URL")
    return AsyncMongoClient(url, tz_aware=True) if url else None


@pytest.fixture(autouse=True)
def db(mongo):
    """An empty database for each test"""
    if mongo is not None:
        name = f"fotbollsliv_test_{uuid.uuid4().hex[:8]}"
        database = mongo[name]
    else:
        database = AsyncDatabase(mongomock.MongoClient(tz_aware=True)["test"])
    server.app.dependency_overrides[find_db] = lambda: database
    yield database
    server.app.dependency_overrides.clear()
    if mongo is not None:
        with MongoClient(os.environ["TEST_MONGO_URL"]) as cleaner:
            cleaner.drop_database(name)


@pytest.fixture
def call(api_client):
    """Run an async function on the event loop of the API"""
    return api_client.portal.call


@pytest.fixture
def open_accounts(call, db):
    """The owner has let visitors create accounts"""
    call(db["settings"].update_one, {"_id": "site"}, {"$set": {"accounts_open": True}}, True)


@pytest.fixture
def run(call, db):
    """Run an automation now, whatever its schedule says"""
    return lambda key: call(automation.run_job, db, automation.JOBS[key])


@pytest.fixture
def clock():
    """It is an early morning in the season that has just started. The clock stands still until somebody shifts it."""
    with time_machine.travel(datetime(NEW_SEASON, 4, 10, 3, 30, tzinfo=timezone.utc), tick=False) as clock:
        yield clock


@pytest.fixture
def tick(api_client, clock):
    """Let some time pass and see which automations that run"""
    def move_and_tick(**time):
        clock.shift(timedelta(**time))
        response = api_client.get("/api/cron/tick", headers={"Authorization": "Bearer test-secret"})
        assert response.status_code == 200
        return {run["job"]: run["status"] for run in response.json()["runs"]}
    return move_and_tick
