"""Accounts, and the teams that somebody follows"""
import asyncio
import hashlib
import re
import secrets
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

import content
from content import normalize_name
from database import get_db

router = APIRouter(prefix="/api", dependencies=[Depends(content.fresh_content)])

SESSION_SECONDS = 90 * 24 * 3600
PASSWORD_MIN_LENGTH = 8
MAX_FAILED_LOGINS = 10  # For one account, within the time below
FAILED_LOGIN_SECONDS = 15 * 60


class LoginRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)

class RegisterRequest(LoginRequest):
    name: str = Field(max_length=100)


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def public_user(user: dict) -> dict:
    return {"email": user["_id"], **{key: user[key] for key in ("user_id", "name", "followed_teams")}}


async def create_user(db, name: str, email: str, password: str, **fields) -> dict:
    email, name = normalize_name(email.strip()), name.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "E-postadressen ser inte rätt ut")
    if not name:
        raise HTTPException(400, "Fyll i namn")
    user = {
        "_id": email,  # So that an address can never be registered twice
        "user_id": secrets.token_hex(12),
        "name": name,
        **await new_password(password),
        "followed_teams": [],
        "failed_logins": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
        **fields,
    }
    try:
        await db["users"].insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(400, "E-postadressen är redan registrerad")
    return user


async def new_password(password: str) -> dict:
    """The fields to save for a password"""
    if len(password) < PASSWORD_MIN_LENGTH:
        raise HTTPException(400, f"Lösenordet måste ha minst {PASSWORD_MIN_LENGTH} tecken")
    salt = secrets.token_bytes(16)
    return {"salt": salt, "password_hash": await asyncio.to_thread(hash_password, password, salt)}


@router.post("/auth/register")
async def register(request: RegisterRequest, db=Depends(get_db)):
    await content.refresh(db)
    if not content.current.settings.get("accounts_open"):  # Set in the admin panel
        raise HTTPException(403, "Det går inte att skapa konto än")
    return {"user": public_user(await create_user(db, request.name, request.email, request.password))}


async def check_login(db, email: str, password: str) -> dict:
    """The user, if the password is right"""
    now = time.time()
    user = await db["users"].find_one({"_id": normalize_name(email.strip())})
    if not user:
        raise HTTPException(401, "Fel e-post eller lösenord")

    failed = user["failed_logins"]  # Times, at most MAX_FAILED_LOGINS
    if len(failed) == MAX_FAILED_LOGINS and failed[0] > now - FAILED_LOGIN_SECONDS:
        raise HTTPException(429, "För många misslyckade försök. Vänta en kvart och försök igen.")
    password_hash = await asyncio.to_thread(hash_password, password, user["salt"])
    if not secrets.compare_digest(password_hash, user["password_hash"]):
        await db["users"].update_one(
            {"_id": user["_id"]}, {"$push": {"failed_logins": {"$each": [now], "$slice": -MAX_FAILED_LOGINS}}}
        )
        raise HTTPException(401, "Fel e-post eller lösenord")
    await db["users"].update_one({"_id": user["_id"]}, {"$set": {"failed_logins": []}})
    return user


async def start_session(db, user: dict, seconds: int = SESSION_SECONDS, **fields) -> str:
    """The token that the browser or the app shows us from now on"""
    session_token = secrets.token_urlsafe(32)
    await db["sessions"].delete_many({"email": user["_id"], "expires_at": {"$lt": time.time()}})
    await db["sessions"].insert_one(
        {"_id": make_session_id(session_token), "email": user["_id"], "expires_at": time.time() + seconds, **fields}
    )
    return session_token


@router.post("/auth/login")
async def login(request: LoginRequest, db=Depends(get_db)):
    user = await check_login(db, request.email, request.password)
    return {"user": public_user(user), "session_token": await start_session(db, user)}


def make_session_id(session_token: str) -> str:
    """Only this is stored, so that nobody can log in with what is in the database"""
    return hashlib.sha256(session_token.encode()).hexdigest()


def get_session_id(x_session_token: str = Header("")) -> str:
    if not x_session_token:
        raise HTTPException(401, "Ej inloggad")
    return make_session_id(x_session_token)


async def get_user(session_id: str = Depends(get_session_id), db=Depends(get_db)) -> dict:
    session = await db["sessions"].find_one({"_id": session_id})
    user = session and session["expires_at"] > time.time() and await db["users"].find_one({"_id": session["email"]})
    if not user:
        raise HTTPException(401, "Ej inloggad")
    return user


@router.post("/auth/logout")
async def logout(session_id: str = Depends(get_session_id), db=Depends(get_db)):
    await db["sessions"].delete_one({"_id": session_id})
    return {"status": "ok"}


@router.get("/auth/me")
async def get_me(user: dict = Depends(get_user)):
    return public_user(user)


# --- Follow teams ---

class FollowTeamRequest(BaseModel):
    team_id: str


@router.get("/user/followed-teams")
async def get_followed_teams(user: dict = Depends(get_user)):
    return {"followed_teams": user["followed_teams"]}


@router.post("/user/follow-team")
async def follow_team(body: FollowTeamRequest, user: dict = Depends(get_user), db=Depends(get_db)):
    team_id = content.current.register.followed_as(body.team_id)
    if team_id not in content.current.ids:
        raise HTTPException(404, "Laget hittades inte")
    await db["users"].update_one({"_id": user["_id"]}, {"$addToSet": {"followed_teams": team_id}})
    return {"status": "ok"}


@router.post("/user/unfollow-team")
async def unfollow_team(body: FollowTeamRequest, user: dict = Depends(get_user), db=Depends(get_db)):
    """Also if the user began to follow it when it had another name"""
    now = content.current.register.followed_as
    same = [team_id for team_id in user["followed_teams"] if now(team_id) == now(body.team_id)]
    await db["users"].update_one({"_id": user["_id"]}, {"$pull": {"followed_teams": {"$in": same}}})
    return {"status": "ok"}
