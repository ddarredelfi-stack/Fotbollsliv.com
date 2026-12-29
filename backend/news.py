"""
News from other sites. An automation collects them in the database. Without a database, or if the automation has
stopped, the sites are asked when somebody visits the news page.
"""
import asyncio
import html
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional
from xml.etree import ElementTree

import httpx
from pymongo import UpdateOne
from pymongo.errors import PyMongoError

import content

logger = logging.getLogger(__name__)

SOURCES = [  # Can be changed in the admin panel
    {"name": "Fotbolldirekt", "url": "https://fotbolldirekt.se/feed/", "on": True},
    {"name": "Bollsvenskan", "url": "https://bollsvenskan.se/feed/", "on": True},
    {"name": "SVT Fotboll", "url": "https://www.svt.se/sport/fotboll/rss.xml", "on": True},
]
NEWS_TTL = 600
SHOWN = 60  # Articles on the news page
READ = 5 * SHOWN  # From the database, since many of them are about something else than our teams
TOO_OLD = timedelta(hours=2)  # The automation has stopped

_news: dict[str, List[dict]] = {}  # The latest from each source, which is kept while the source is down
_news_cached_at = 0.0


def get_sources() -> List[dict]:
    return content.current.settings.get("news_sources", SOURCES)


def plain_text(text: Optional[str]) -> str:
    """The feeds contain HTML, and some end every summary with "The post ... appeared first on ..."."""
    text = re.sub(r"<p>The post .* appeared first on .*", "", text or "", flags=re.DOTALL)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def parse_feed(source: str, xml: bytes) -> List[dict]:
    items = []
    for item in ElementTree.fromstring(xml).iter("item"):
        link = (item.findtext("link") or "").strip()
        if not link.startswith(("https://", "http://")):  # The app opens the link, so it must not be a script
            continue
        items.append({
            "id": item.findtext("guid") or link,
            "title": plain_text(item.findtext("title")),
            "link": link,
            "source": source,
            "summary": plain_text(item.findtext("description")) or None,
            "published": parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc),
        })
    return items


async def fetch_feeds(sources: List[dict]) -> dict:
    """The name of each source -> its articles, or the exception if it failed"""
    async def fetch(client: httpx.AsyncClient, source: dict):
        try:
            resp = await client.get(source["url"])
            resp.raise_for_status()
            return parse_feed(source["name"], resp.content)
        except (httpx.HTTPError, httpx.InvalidURL, ElementTree.ParseError, ValueError, TypeError) as e:
            logger.warning(f"News from {source['name']} failed: {e!r}")
            return e

    async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
        results = await asyncio.gather(*(fetch(client, source) for source in sources))
    return {source["name"]: result for source, result in zip(sources, results)}


async def save_news(db, items: List[dict]) -> int:
    """How many of them that are new"""
    if not items:
        return 0
    now = datetime.now(timezone.utc)
    result = await db["news"].bulk_write([
        UpdateOne(
            {"_id": item["id"]},
            {"$set": {key: value for key, value in item.items() if key != "id"},
             "$setOnInsert": {"hidden": False, "found_at": now}},
            upsert=True,
        ) for item in items
    ], ordered=False)
    return result.upserted_count


async def read_news(db) -> Optional[dict]:
    """The articles that the automation has collected. None if it has stopped, which is not the same as when somebody has
    chosen in the panel to collect them once a day."""
    settings = content.current.settings
    fetched_at = settings.get("news_fetched_at")
    if db is None or not fetched_at:
        return None
    if datetime.now(timezone.utc) - max(fetched_at, settings.get("last_tick_at", fetched_at)) > TOO_OLD:
        return None
    names = [source["name"] for source in get_sources() if source["on"]]
    try:
        found = db["news"].find({"hidden": False, "source": {"$in": names}})
        docs = await found.sort("published", -1).limit(READ).to_list()
    except PyMongoError as e:
        logger.error(f"Asking the news sites, since the database failed: {e!r}")
        return None
    keys = ("title", "link", "source", "summary", "published")
    return {
        "items": [{"id": doc["_id"], **{key: doc[key] for key in keys}} for doc in docs],
        "sources": [{"name": name} for name in names if any(doc["source"] == name for doc in docs)],
        "cached_at": fetched_at,
    }


async def find_hidden(db) -> set[str]:
    """The ids of the articles that somebody has hidden in the panel"""
    if db is None:
        return set()
    try:
        return {article["_id"] for article in await db["news"].find({"hidden": True}, {"_id": 1}).to_list()}
    except PyMongoError:
        return set()


async def ask_the_sites(db) -> Optional[dict]:
    """None if there is nothing to show"""
    global _news_cached_at
    sources = [source for source in get_sources() if source["on"]]
    if time.time() - _news_cached_at > NEWS_TTL:
        results = await fetch_feeds(sources)
        found = {name: items for name, items in results.items() if isinstance(items, list)}
        _news.update(found)
        if found:
            _news_cached_at = time.time()
    names = [source["name"] for source in sources if source["name"] in _news]
    if not names:
        return None
    hidden = await find_hidden(db)
    items = [item for name in names for item in _news[name] if item["id"] not in hidden]
    return {
        "items": sorted(items, key=lambda item: item["published"], reverse=True),
        "sources": [{"name": name} for name in names],
        "cached_at": datetime.fromtimestamp(_news_cached_at, timezone.utc),
    }
