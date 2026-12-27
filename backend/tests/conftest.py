"""
The tests run the API in-process against a fake data source and a fake Expo, so they never touch the network.

The database is a small in-memory stand-in. To run the same tests against a real MongoDB:
    TEST_MONGO_URL=mongodb://localhost:27017 pytest
"""
import copy
import json
import os
import uuid

# Before server is imported, so that a developer's own .env is never used in the tests
os.environ.update(
    UPSTREAM_API_URL="http://source.test/api", MONGO_URL="", DB_NAME="", CRON_SECRET="test-secret", CORS_ORIGINS=""
)

import httpx
import pytest
from fastapi.testclient import TestClient
from pymongo import AsyncMongoClient, MongoClient

import fake_source
import server


class FakeNetwork(httpx.AsyncBaseTransport):
    """Receives everything the server sends out"""

    def __init__(self):
        self.source = httpx.ASGITransport(app=fake_source.app)
        self.source_error = None  # An exception or a response to give instead of the source's own answer
        self.source_calls = 0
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

        assert request.url.host == "source.test", f"Unexpected request to {request.url}"
        self.source_calls += 1
        if isinstance(self.source_error, Exception):
            raise self.source_error
        return self.source_error or await self.source.handle_async_request(request)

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

    async def update_one(self, query, update, upsert):
        self.docs.setdefault(query["_id"], {"_id": query["_id"]}).update(copy.deepcopy(update["$set"]))

    async def find_one(self, query):
        return copy.deepcopy(self.docs.get(query["_id"]))

    def find(self, query):
        assert query == {"enabled": True, "team_ids": {"$ne": []}}
        self.found = [copy.deepcopy(d) for d in self.docs.values() if d["enabled"] and d["team_ids"]]
        return self

    async def to_list(self, _):
        return self.found

    async def delete_many(self, query):
        for _id in query["_id"]["$in"]:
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
    fake_source.reset()
    server._cache.clear()
    return fake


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
        database = {"push_tokens": FakeCollection(), "team_snapshots": FakeCollection()}
    server.app.dependency_overrides[server.get_db] = lambda: database
    yield database
    server.app.dependency_overrides.clear()
    if mongo is not None:
        with MongoClient(os.environ["TEST_MONGO_URL"]) as cleaner:
            cleaner.drop_database(name)


@pytest.fixture
def expire_cache():
    """Pretend that enough time has passed for all cached answers to be too old"""
    def expire():
        for key, (_, data) in server._cache.items():
            server._cache[key] = (0, data)
    return expire


@pytest.fixture
def play(expire_cache):
    """Let a team play a match, and let the server see it"""
    def play_match(team_id, season=fake_source.THIS_YEAR):
        team = fake_source.play(team_id, season)
        expire_cache()
        return team
    return play_match
