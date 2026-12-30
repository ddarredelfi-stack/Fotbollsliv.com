"""
The tests run the API in-process on the real season files, but against fake news sites and a fake Expo, so they never
touch the network.

The database is an imitation of MongoDB in memory. To run the same tests against a real MongoDB:
    TEST_MONGO_URL=mongodb://localhost:27017 pytest
"""
import copy
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

# Before server is imported, so that a developer's own .env is never used in the tests
os.environ.update(
    MONGO_URL="", MONGODB_URI="", DB_NAME="", CRON_SECRET="test-secret", ADMIN_SETUP_CODE="test-code", CORS_ORIGINS="",
    BUFFER_API_KEY="",
)

import httpx
import mongomock
import pytest
import time_machine
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient, MongoClient

import automation
import buffer
import content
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
