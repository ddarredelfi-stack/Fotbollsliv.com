"""
MongoDB has everything that changes while the site is running: accounts, devices for notifications, what the automations
do and what is changed in the admin panel. Without it visitors still see the site, from the files in data/.
"""
import secrets
from datetime import datetime, timezone

from fastapi import Depends, HTTPException
from pymongo import AsyncMongoClient

from config import DB_NAME, MONGO_URL

mongo_client = AsyncMongoClient(MONGO_URL, serverSelectionTimeoutMS=5000, tz_aware=True) if MONGO_URL else None


def find_db():
    """The database, or None if there is none"""
    return mongo_client[DB_NAME] if mongo_client is not None else None


def get_db(db=Depends(find_db)):
    """For everything that cannot work without the database"""
    if db is None:
        raise HTTPException(503, "Konton och notiser är inte påslagna än")
    return db


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


async def log_change(db, by: str, text: str):
    """For the list of changes in the admin panel"""
    await db["changes"].insert_one({"_id": secrets.token_hex(8), "at": now_utc(), "by": by, "text": text})
