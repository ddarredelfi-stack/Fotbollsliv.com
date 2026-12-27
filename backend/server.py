from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter, Depends, Header, Query, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import asyncio
import os
import logging
import httpx
import time
import hashlib
import html
import json
import math
import random
import re
import secrets
import unicodedata
from email.utils import parsedate_to_datetime
from pathlib import Path
from xml.etree import ElementTree
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone
from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

ROOT_DIR = Path(__file__).parent
DATA_DIR = ROOT_DIR / "data"
load_dotenv(ROOT_DIR / '.env')

# All settings are documented in .env.example. "or" lets an empty variable mean "use the default".
MONGO_URL = os.environ.get("MONGO_URL") or os.environ.get("MONGODB_URI")
DB_NAME = os.environ.get("DB_NAME") or "fotbollsliv"
CRON_SECRET = os.environ.get("CRON_SECRET")
CORS_ORIGINS = [origin.strip() for origin in (os.environ.get("CORS_ORIGINS") or "*").split(",")]
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- MongoDB (only used for accounts and notifications, the rest of the API works without it) ---
mongo_client = AsyncMongoClient(MONGO_URL, serverSelectionTimeoutMS=5000) if MONGO_URL else None


def get_db():
    if mongo_client is None:
        raise HTTPException(503, "Konton och notiser är inte påslagna än")
    return mongo_client[DB_NAME]


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(f"Seasons: {sorted(SEASONS)}")
    if mongo_client is None:
        logger.warning("MONGO_URL is not set: accounts and notifications are disabled")
    if not CRON_SECRET:
        logger.warning("CRON_SECRET is not set: /api/notifications/send-push is disabled")
    yield
    if mongo_client is not None:
        await mongo_client.close()


app = FastAPI(title="Fotbollsliv API", lifespan=lifespan)
api_router = APIRouter(prefix="/api")


@app.exception_handler(PyMongoError)
async def database_error(_: Request, exc: PyMongoError):
    logger.error(f"MongoDB error: {exc}")
    return JSONResponse({"detail": "Databasen svarar inte just nu. Försök igen om en stund."}, 503)


# --- Season data (files in data/seasons, written by import_season.py) ---

# From the top division down
MULTIPLIERS = {
    "Allsvenskan": 3.0,
    "Superettan": 2.5,
    "Division 1": 2.0,
    "Division 2": 1.6,
    "Division 3": 1.3,
    "Division 4": 1.0,
    "Division 5": 0.8,
    "Division 6": 0.6,
    "Division 7": 0.4,
}


def make_team_id(name: str) -> str:
    """"Örgryte IS" becomes "orgryte-is", so that a team keeps its id from season to season."""
    ascii_name = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def load_season(path: Path) -> dict:
    """Read a season and work out everything that follows from the results: points, ranking and weighted goals."""
    data = json.loads(path.read_text("utf-8"))

    teams = []
    for team in data["teams"]:
        points = 3 * team["wins"] + team["draws"]
        teams.append({
            **team,
            "team_id": make_team_id(team["team_name"]),
            "matches_played": team["wins"] + team["draws"] + team["losses"],
            "goal_difference": team["goals_for"] - team["goals_against"],
            "points": points,
            "weighted_points": round(points * MULTIPLIERS[team["division"]], 1),
        })
    teams.sort(key=lambda t: (-t["weighted_points"], -t["goal_difference"], -t["goals_for"], t["team_name"]))
    for rank, team in enumerate(teams, 1):
        team["rank"] = team["display_rank"] = rank

    players = []
    for player in data["scorers"]:
        multiplier = MULTIPLIERS[player["division"]]
        players.append({
            "matches": None,  # Unknown, unless the file says otherwise
            **player,
            "season": data["season"],
            "multiplier": multiplier,
            "weighted_goals": round(player["goals"] * multiplier, 1),
        })
    players.sort(key=lambda p: (-p["weighted_goals"], p["player_name"]))
    for i, player in enumerate(players):
        same_as_above = i > 0 and player["weighted_goals"] == players[i - 1]["weighted_goals"]
        player["rank"] = players[i - 1]["rank"] if same_as_above else i + 1

    return {"teams": teams, "players": players, "sources": data["source"]}


SEASONS = {int(path.stem): load_season(path) for path in (DATA_DIR / "seasons").glob("*.json")}


def get_entries(kind: str, season: int, division: Optional[str] = None) -> List[dict]:
    """The "teams" or "players" of a season, best first. Empty for a season without a file."""
    entries = SEASONS[season][kind] if season in SEASONS else []
    return [e for e in entries if not division or e["division"] == division]


def divisions_of(entries: List[dict]) -> List[str]:
    """From the top division down"""
    return [division for division in MULTIPLIERS if any(e["division"] == division for e in entries)]


def default_season() -> int:
    """The latest season in which matches have been played"""
    played = [season for season in SEASONS if any(t["matches_played"] for t in get_entries("teams", season))]
    return max(played or SEASONS)


async def season_param(season: Optional[int] = Query(None)) -> int:
    return season if season is not None else default_season()


def normalize_name(name: str) -> str:
    """"Malmö" can be written with one or two characters for the ö. Make them compare equal."""
    return unicodedata.normalize("NFC", name).lower()


# --- Blog and ads (files in data/, edited by hand) ---

BLOG = sorted(json.loads((DATA_DIR / "blog.json").read_text("utf-8")), key=lambda p: p["published_at"], reverse=True)
ADS = json.loads((DATA_DIR / "ads.json").read_text("utf-8"))


# --- News from other sites ---

NEWS_FEEDS = {
    "Fotbolldirekt": "https://fotbolldirekt.se/feed/",
    "Bollsvenskan": "https://bollsvenskan.se/feed/",
    "SVT Fotboll": "https://www.svt.se/sport/fotboll/rss.xml",
}
NEWS_TTL = 600
_news: dict[str, List[dict]] = {}  # The latest from each source, which is kept while the source is down
_news_cached_at = 0.0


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
            "published": parsedate_to_datetime(item.findtext("pubDate")).astimezone(timezone.utc).isoformat(),
        })
    return items


async def refresh_news():
    global _news_cached_at

    async def fetch(client: httpx.AsyncClient, source: str, url: str) -> bool:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
            _news[source] = parse_feed(source, resp.content)
            return True
        except (httpx.HTTPError, ElementTree.ParseError, ValueError) as e:
            logger.warning(f"News from {source} failed: {e!r}")
            return False

    async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
        if any(await asyncio.gather(*(fetch(client, source, url) for source, url in NEWS_FEEDS.items()))):
            _news_cached_at = time.time()


def cache_in_cdn(response: Response):
    """Lets a CDN in front of the server, such as Vercel's, give the same answer to everybody for ten minutes, and
    after that while it asks for a new one. A new deploy empties Vercel's CDN, so new results are visible at once."""
    response.headers["Cache-Control"] = "public, max-age=0, s-maxage=600, stale-while-revalidate=86400"


def cache_news_in_cdn(response: Response):
    """Without the last part above, which would show yesterday's news to the first visitor of the day"""
    response.headers["Cache-Control"] = f"public, max-age=0, s-maxage={NEWS_TTL}"


# --- Data endpoints ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "3.0.0"}


@api_router.get("/marathon-table", dependencies=[Depends(cache_in_cdn)])
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    teams = get_entries("teams", season, division)
    return {
        "entries": teams[(page - 1) * per_page:page * per_page],
        "total": len(teams),
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, math.ceil(len(teams) / per_page)),
        "season": season,
    }


@api_router.get("/top-scorers", dependencies=[Depends(cache_in_cdn)])
async def get_top_scorers(division: Optional[str] = None, season: int = Depends(season_param)):
    players = get_entries("players", season, division)
    return {
        "players": players,
        "total": len(players),
        "computed_stats": {
            "total_scorers": len(players),
            "total_goals": sum(p["goals"] for p in players),
            # A player who changed clubs has both: "Nordic United/Östers IF"
            "unique_teams": len({team for p in players for team in p["team_name"].split("/")}),
            "divisions": len(divisions_of(players)),
        },
    }


@api_router.get("/ads", dependencies=[Depends(cache_in_cdn)])
async def get_ads():
    return {"ads": ADS}


@api_router.get("/seasons", dependencies=[Depends(cache_in_cdn)])
async def get_seasons():
    return {"seasons": sorted(SEASONS, reverse=True), "default_season": default_season()}


@api_router.get("/divisions", dependencies=[Depends(cache_in_cdn)])
async def get_divisions(season: int = Depends(season_param)):
    return {
        "divisions": divisions_of(get_entries("teams", season)),
        "scorer_divisions": divisions_of(get_entries("players", season)),
    }


@api_router.get("/news", dependencies=[Depends(cache_news_in_cdn)])
async def get_news():
    if time.time() - _news_cached_at > NEWS_TTL:
        await refresh_news()
    if not _news:
        raise HTTPException(503, "Nyheterna går inte att hämta just nu. Försök igen om en stund.")
    items = [item for source_items in _news.values() for item in source_items]
    return {
        "items": sorted(items, key=lambda item: item["published"], reverse=True),
        "sources": [{"name": source} for source in NEWS_FEEDS if source in _news],
        "cached_at": datetime.fromtimestamp(_news_cached_at, timezone.utc).isoformat(),
    }


@api_router.get("/blog", dependencies=[Depends(cache_in_cdn)])
async def get_blog():
    return {"posts": BLOG}


@api_router.get("/stats", dependencies=[Depends(cache_in_cdn)])
async def get_stats(season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    total_goals = sum(e.get("goals_for", 0) for e in entries)
    total_matches = sum(e.get("matches_played", 0) for e in entries) // 2

    # Find highlight teams from ALL entries
    top_team = entries[0] if entries else None
    most_goals_team = max(entries, key=lambda e: e.get("goals_for", 0)) if entries else None
    best_defense_team = min(
        [e for e in entries if e.get("matches_played", 0) > 0],
        key=lambda e: e.get("goals_against", 999),
        default=None,
    )
    best_goal_diff_team = max(entries, key=lambda e: e.get("goal_difference", 0)) if entries else None
    best_win_pct_team = max(
        [e for e in entries if e.get("matches_played", 0) > 5],
        key=lambda e: e.get("wins", 0) / e.get("matches_played", 1),
        default=None,
    )

    # Same random team for everyone, all week
    year, week, _ = datetime.now(timezone.utc).isocalendar()
    by_name = sorted(entries, key=lambda e: e.get("team_name", ""))
    weekly_team = random.Random(f"{year}-{week}").choice(by_name) if by_name else None

    divisions = divisions_of(entries)

    def safe_team(t):
        if not t:
            return None
        return {
            "team_name": t.get("team_name"),
            "division": t.get("division"),
            "goals_for": t.get("goals_for"),
            "goals_against": t.get("goals_against"),
            "goal_difference": t.get("goal_difference"),
            "weighted_points": t.get("weighted_points"),
            "wins": t.get("wins"),
            "matches_played": t.get("matches_played"),
        }

    # Count teams per division
    division_counts = {}
    for e in entries:
        div = e.get("division", "Okänd")
        division_counts[div] = division_counts.get(div, 0) + 1

    return {
        "total_teams": len(entries),
        "total_goals": total_goals,
        "total_matches": total_matches,
        "divisions": len(divisions),
        "division_names": divisions,
        "division_counts": division_counts,
        "season_started": total_matches > 0,
        "top_team": safe_team(top_team),
        "most_goals_team": safe_team(most_goals_team),
        "best_defense_team": safe_team(best_defense_team),
        "best_goal_diff_team": safe_team(best_goal_diff_team),
        "best_win_pct_team": safe_team(best_win_pct_team),
        "week": week,
        "weekly_team": safe_team(weekly_team),
        "sources": SEASONS[season]["sources"] if season in SEASONS else [],
    }


@api_router.get("/teams-list", dependencies=[Depends(cache_in_cdn)])
async def get_teams_list(season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/search-teams", dependencies=[Depends(cache_in_cdn)])
async def search_teams(
    q: str = Query(..., min_length=2),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    entries = get_entries("teams", season)
    query = normalize_name(q)
    results = [
        e for e in entries
        if query in normalize_name(e["team_name"]) and (not division or e.get("division") == division)
    ]
    return {"results": results[:20], "total": len(results), "query": q}


def find_team(entries: List[dict], name: str) -> dict:
    for e in entries:
        if normalize_name(e["team_name"]) == normalize_name(name):
            return e
    raise HTTPException(404, f"Lag '{name}' hittades inte")


@api_router.get("/team", dependencies=[Depends(cache_in_cdn)])
async def get_team(name: str = Query(...), season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    return {"team": find_team(entries, name), "season": season}


@api_router.get("/compare-teams", dependencies=[Depends(cache_in_cdn)])
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    return {"team1": find_team(entries, team1), "team2": find_team(entries, team2), "season": season}


# --- Accounts ---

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


@api_router.post("/auth/register")
async def register(request: RegisterRequest, db=Depends(get_db)):
    email, name = normalize_name(request.email.strip()), request.name.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "E-postadressen ser inte rätt ut")
    if not name:
        raise HTTPException(400, "Fyll i namn")
    if len(request.password) < PASSWORD_MIN_LENGTH:
        raise HTTPException(400, f"Lösenordet måste ha minst {PASSWORD_MIN_LENGTH} tecken")

    salt = secrets.token_bytes(16)
    user = {
        "_id": email,  # So that an address can never be registered twice
        "user_id": secrets.token_hex(12),
        "name": name,
        "salt": salt,
        "password_hash": await asyncio.to_thread(hash_password, request.password, salt),
        "followed_teams": [],
        "failed_logins": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        await db["users"].insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(400, "E-postadressen är redan registrerad")
    return {"user": public_user(user)}


@api_router.post("/auth/login")
async def login(request: LoginRequest, db=Depends(get_db)):
    now = time.time()
    user = await db["users"].find_one({"_id": normalize_name(request.email.strip())})
    if not user:
        raise HTTPException(401, "Fel e-post eller lösenord")

    failed = user["failed_logins"]  # Times, at most MAX_FAILED_LOGINS
    if len(failed) == MAX_FAILED_LOGINS and failed[0] > now - FAILED_LOGIN_SECONDS:
        raise HTTPException(429, "För många misslyckade försök. Vänta en kvart och försök igen.")
    password_hash = await asyncio.to_thread(hash_password, request.password, user["salt"])
    if not secrets.compare_digest(password_hash, user["password_hash"]):
        await db["users"].update_one(
            {"_id": user["_id"]}, {"$push": {"failed_logins": {"$each": [now], "$slice": -MAX_FAILED_LOGINS}}}
        )
        raise HTTPException(401, "Fel e-post eller lösenord")

    session_token = secrets.token_urlsafe(32)
    await db["users"].update_one({"_id": user["_id"]}, {"$set": {"failed_logins": []}})
    await db["sessions"].delete_many({"email": user["_id"], "expires_at": {"$lt": now}})
    await db["sessions"].insert_one(
        {"_id": make_session_id(session_token), "email": user["_id"], "expires_at": now + SESSION_SECONDS}
    )
    return {"user": public_user(user), "session_token": session_token}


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


@api_router.post("/auth/logout")
async def logout(session_id: str = Depends(get_session_id), db=Depends(get_db)):
    await db["sessions"].delete_one({"_id": session_id})
    return {"status": "ok"}


@api_router.get("/auth/me")
async def get_me(user: dict = Depends(get_user)):
    return public_user(user)


# --- Follow teams ---

class FollowTeamRequest(BaseModel):
    team_id: str


@api_router.get("/user/followed-teams")
async def get_followed_teams(user: dict = Depends(get_user)):
    return {"followed_teams": user["followed_teams"]}


@api_router.post("/user/follow-team")
async def follow_team(body: FollowTeamRequest, user: dict = Depends(get_user), db=Depends(get_db)):
    if not any(team["team_id"] == body.team_id for season in SEASONS for team in get_entries("teams", season)):
        raise HTTPException(404, "Laget hittades inte")
    await db["users"].update_one({"_id": user["_id"]}, {"$addToSet": {"followed_teams": body.team_id}})
    return {"status": "ok"}


@api_router.post("/user/unfollow-team")
async def unfollow_team(body: FollowTeamRequest, user: dict = Depends(get_user), db=Depends(get_db)):
    await db["users"].update_one({"_id": user["_id"]}, {"$pull": {"followed_teams": body.team_id}})
    return {"status": "ok"}


# --- Push Notification Models ---
class PushTokenRequest(BaseModel):
    push_token: str
    team_ids: List[str] = []

class NotificationPrefsRequest(BaseModel):
    push_token: str
    team_ids: List[str] = []
    enabled: bool = True


# --- Push Notification Endpoints ---
@api_router.post("/notifications/register")
async def register_push_token(body: PushTokenRequest, db=Depends(get_db)):
    await save_push_token(db, body.push_token, body.team_ids, True)
    return {"status": "ok", "message": "Push-token registrerad"}


@api_router.post("/notifications/update-teams")
async def update_notification_teams(body: NotificationPrefsRequest, db=Depends(get_db)):
    await save_push_token(db, body.push_token, body.team_ids, body.enabled)
    return {"status": "ok"}


async def save_push_token(db, push_token: str, team_ids: List[str], enabled: bool):
    # The token is the _id, so one device can never be registered twice
    await db["push_tokens"].update_one(
        {"_id": push_token},
        {"$set": {
            "team_ids": team_ids,
            "enabled": enabled,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )


# A snapshot is how the table looked the last time somebody asked. Every device has its own ("device:..."),
# and the push job has one ("push"), so that one user's check does not use up everybody else's news.

def team_key(team: dict) -> str:
    return team.get("team_id") or team.get("team_name", "")


async def load_snapshot(db, owner: str, season: int) -> dict:
    snapshot = await db["team_snapshots"].find_one({"_id": f"{season}:{owner}"})
    return {t["team"]: t for t in snapshot["teams"]} if snapshot else {}


async def save_snapshot(db, owner: str, season: int, teams: List[dict]):
    await db["team_snapshots"].update_one(
        {"_id": f"{season}:{owner}"},
        {"$set": {
            "teams": [
                {"team": team_key(t), "matches_played": t.get("matches_played", 0), "rank": t.get("rank", 0)}
                for t in teams
            ],
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }},
        upsert=True,
    )


def teams_that_played(teams: List[dict], snapshot: dict) -> List[tuple]:
    """(team, old values) for each team with more matches now than in the snapshot."""
    pairs = [(t, snapshot.get(team_key(t))) for t in teams]
    return [(t, old) for t, old in pairs if old and t.get("matches_played", 0) > old["matches_played"]]


def is_followed(team: dict, team_ids: List[str]) -> bool:
    return team.get("team_id") in team_ids or team.get("team_name") in team_ids


@api_router.post("/notifications/check-updates")
async def check_team_updates(body: PushTokenRequest, db=Depends(get_db)):
    """Check if followed teams have new stats (= played a match) since this device last asked."""
    if not body.team_ids:
        return {"updates": [], "message": "Inga lag att bevaka"}

    season = max(SEASONS)
    entries = get_entries("teams", season)
    followed = [e for e in entries if is_followed(e, body.team_ids)]
    device = f"device:{body.push_token}"
    updates = []

    for team, old in teams_that_played(followed, await load_snapshot(db, device, season)):
        name = team.get("team_name")
        current_matches = team.get("matches_played", 0)
        current_points = team.get("weighted_points", 0)
        current_rank = team.get("rank", 0)
        new_matches = current_matches - old["matches_played"]
        rank_change = old["rank"] - current_rank
        rank_text = ""
        if rank_change > 0:
            rank_text = f" och klättrat {rank_change} placeringar till #{current_rank}"
        elif rank_change < 0:
            rank_text = f" och fallit {abs(rank_change)} placeringar till #{current_rank}"

        updates.append({
            "team_name": name,
            "title": f"{name} har spelat!",
            "body": f"{name} har spelat {new_matches} ny(a) match(er){rank_text}. Poäng: {current_points} VP.",
            "rank": current_rank,
            "matches_played": current_matches,
            "points": current_points,
        })

    await save_snapshot(db, device, season, followed)
    return {"updates": updates}


def require_cron_secret(x_cron_secret: str = Header("")):
    if not CRON_SECRET:
        raise HTTPException(503, "CRON_SECRET är inte satt på servern")
    if not secrets.compare_digest(x_cron_secret.encode(), CRON_SECRET.encode()):
        raise HTTPException(401, "Fel eller saknad X-Cron-Secret")


@api_router.post("/notifications/send-push", dependencies=[Depends(require_cron_secret)])
async def send_push_notifications(db=Depends(get_db)):
    """Notify all registered devices whose teams have played since the last run. Meant for a scheduled job."""
    season = max(SEASONS)
    entries = get_entries("teams", season)
    played = [team for team, _ in teams_that_played(entries, await load_snapshot(db, "push", season))]
    registrations = await db["push_tokens"].find({"enabled": True, "team_ids": {"$ne": []}}).to_list(None)
    messages = [
        {
            "to": reg["_id"],
            "title": f"{team.get('team_name')} har spelat!",
            "body": f"Ny match! Poäng: {team.get('weighted_points', 0)} VP, Rank: #{team.get('rank', 0)}",
            "data": {"team_name": team.get("team_name")},
            "sound": "default",
        }
        for reg in registrations
        for team in played
        if is_followed(team, reg["team_ids"])
    ]

    # Send via Expo Push API, which answers with one ticket per message
    tickets = []
    async with httpx.AsyncClient(timeout=15) as client:
        for i in range(0, len(messages), 100):
            batch = messages[i:i+100]
            try:
                resp = await client.post(EXPO_PUSH_URL, json=batch)
                resp.raise_for_status()
                tickets += zip(batch, resp.json()["data"])
            except (httpx.HTTPError, ValueError, KeyError) as e:
                logger.error(f"Push send error: {e!r}")
    if messages and not tickets:
        raise HTTPException(502, "Expo tog inte emot notiserna")  # No snapshot saved: the next run tries again

    await save_snapshot(db, "push", season, entries)

    failed = [(m, t) for m, t in tickets if t.get("status") != "ok"]
    for _, ticket in failed:
        logger.warning(f"Push rejected: {ticket.get('message')}")
    uninstalled = [m["to"] for m, t in failed if (t.get("details") or {}).get("error") == "DeviceNotRegistered"]
    if uninstalled:
        await db["push_tokens"].delete_many({"_id": {"$in": uninstalled}})

    return {"sent": len(tickets) - len(failed), "total_registrations": len(registrations)}


app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
