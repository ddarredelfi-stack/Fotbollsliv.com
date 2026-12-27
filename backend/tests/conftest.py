"""
The tests run the API in-process on the real season files, but against fake news sites and a fake Expo, so they never
touch the network.

The database is a small in-memory stand-in. To run the same tests against a real MongoDB:
    TEST_MONGO_URL=mongodb://localhost:27017 pytest
"""
import copy
import json
import os
import uuid

# Before server is imported, so that a developer's own .env is never used in the tests
os.environ.update(MONGO_URL="", MONGODB_URI="", DB_NAME="", CRON_SECRET="test-secret", CORS_ORIGINS="")

import httpx
import pytest
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient, MongoClient
from pymongo.errors import DuplicateKeyError

import server

PLAYED_SEASON = 2026
NEW_SEASON = PLAYED_SEASON + 1  # Has the same teams, but no matches have been played yet

FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{name}</title>
<item>
  <title>{name}: &#8220;Vi är bäst&#8221;</title>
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
        self.expo_down = False
        self.uninstalled = set()  # Push tokens of phones that no longer have the app
        self.push_batches = []

    async def handle_async_request(self, request):
        if request.url.host == "exp.host":
            if self.expo_down:
                raise httpx.ConnectError("Expo is down")
            batch = json.loads(await request.aread())
            self.push_batches.append(batch)
            return httpx.Response(200, json={"data": [self.ticket(message) for message in batch]})

        assert request.url.host in self.feeds, f"Unexpected request to {request.url}"
        self.feed_calls += 1
        answer = self.feeds[request.url.host]
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, httpx.Response) else httpx.Response(200, text=answer)

    def ticket(self, message):
        if message["to"] in self.uninstalled:
            return {"status": "error", "message": "Not registered", "details": {"error": "DeviceNotRegistered"}}
        return {"status": "ok", "id": uuid.uuid4().hex}

    @property
    def pushes(self):
        return [message for batch in self.push_batches for message in batch]


class FakeCollection:
    """The few MongoDB operations that server.py uses"""

    def __init__(self):
        self.docs = {}

    async def insert_one(self, doc):
        if doc["_id"] in self.docs:
            raise DuplicateKeyError("Duplicate _id")
        self.docs[doc["_id"]] = copy.deepcopy(doc)

    async def update_one(self, query, update, upsert=False):
        if upsert:
            self.docs.setdefault(query["_id"], {"_id": query["_id"]})
        doc = self.docs[query["_id"]]
        (operator, changes), = copy.deepcopy(update).items()
        for field, value in changes.items():
            if operator == "$set":
                doc[field] = value
            elif operator == "$push":
                doc[field] = (doc[field] + value["$each"])[value["$slice"]:]
            elif operator == "$addToSet":
                doc[field] += [value] if value not in doc[field] else []
            elif operator == "$pull":
                doc[field] = [item for item in doc[field] if item != value]
            else:
                raise NotImplementedError(operator)

    async def find_one(self, query):
        return copy.deepcopy(self.docs.get(query["_id"]))

    def find(self, query):
        assert query == {"enabled": True, "team_ids": {"$ne": []}}
        self.found = [copy.deepcopy(d) for d in self.docs.values() if d["enabled"] and d["team_ids"]]
        return self

    async def to_list(self, _):
        return self.found

    async def delete_one(self, query):
        self.docs.pop(query["_id"], None)

    async def delete_many(self, query):
        if "_id" in query:
            old = query["_id"]["$in"]
        else:
            old = [_id for _id, doc in self.docs.items()
                   if doc["email"] == query["email"] and doc["expires_at"] < query["expires_at"]["$lt"]]
        for _id in old:
            self.docs.pop(_id, None)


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
    monkeypatch.setattr(server, "_news", {})
    monkeypatch.setattr(server, "_news_cached_at", 0.0)
    return fake


@pytest.fixture(autouse=True)
def seasons(monkeypatch, tmp_path):
    """The real seasons up to PLAYED_SEASON, and one that has not started"""
    seasons = {year: season for year, season in server.SEASONS.items() if year <= PLAYED_SEASON}
    file = json.loads((server.DATA_DIR / "seasons" / f"{PLAYED_SEASON}.json").read_text("utf-8"))
    results = {"wins": 0, "draws": 0, "losses": 0, "goals_for": 0, "goals_against": 0}
    teams = [team | results for team in file["teams"]]
    new = {"season": NEW_SEASON, "source": [], "teams": teams, "scorers": []}
    (tmp_path / "new.json").write_text(json.dumps(new), "utf-8")
    seasons[NEW_SEASON] = server.load_season(tmp_path / "new.json")
    monkeypatch.setattr(server, "SEASONS", copy.deepcopy(seasons))


@pytest.fixture
def play():
    """Let a team win a match"""
    def play_match(team_id, season=NEW_SEASON):
        team = next(team for team in server.get_entries("teams", season) if team["team_id"] == team_id)
        team["matches_played"] += 1
        team["wins"] += 1
        return team
    return play_match


@pytest.fixture(scope="session")
def mongo():
    url = os.environ.get("TEST_MONGO_URL")
    return AsyncMongoClient(url) if url else None


@pytest.fixture(autouse=True)
def db(mongo):
    """An empty database for each test"""
    if mongo is not None:
        name = f"fotbollsliv_test_{uuid.uuid4().hex[:8]}"
        database = mongo[name]
    else:
        database = {name: FakeCollection() for name in ("users", "sessions", "push_tokens", "team_snapshots")}
    server.app.dependency_overrides[server.get_db] = lambda: database
    yield database
    server.app.dependency_overrides.clear()
    if mongo is not None:
        with MongoClient(os.environ["TEST_MONGO_URL"]) as cleaner:
            cleaner.drop_database(name)
