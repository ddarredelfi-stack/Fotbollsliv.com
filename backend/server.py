from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter, Depends, Header, Query, HTTPException, Request
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
import httpx
import time
import hashlib
import json
import random
import secrets
import unicodedata
from pathlib import Path
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, timezone
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# All settings are documented in .env.example. "or" lets an empty variable mean "use the default".
UPSTREAM_API = (os.environ.get("UPSTREAM_API_URL") or "https://www.fotbollsliv.com/api").rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME") or "fotbollsliv"
CRON_SECRET = os.environ.get("CRON_SECRET")
CORS_ORIGINS = [origin.strip() for origin in (os.environ.get("CORS_ORIGINS") or "*").split(",")]
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- MongoDB (only used for notifications, the rest of the API works without it) ---
mongo_client = AsyncMongoClient(MONGO_URL, serverSelectionTimeoutMS=5000) if MONGO_URL else None


def get_db():
    if mongo_client is None:
        raise HTTPException(503, "Notiser är inte konfigurerade på servern")
    return mongo_client[DB_NAME]


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(f"Data source: {UPSTREAM_API}")
    if mongo_client is None:
        logger.warning("MONGO_URL is not set: notifications are disabled")
    if not CRON_SECRET:
        logger.warning("CRON_SECRET is not set: /api/notifications/send-push is disabled")
    yield
    if mongo_client is not None:
        await mongo_client.close()


def refuse_proxy_loop(x_fotbollsliv_proxy: str = Header("", include_in_schema=False)):
    """If UPSTREAM_API_URL points back at this server every request would call itself forever."""
    if x_fotbollsliv_proxy:
        raise HTTPException(508, "UPSTREAM_API_URL points to this server itself")


app = FastAPI(title="Fotbollsliv API", lifespan=lifespan)
api_router = APIRouter(prefix="/api", dependencies=[Depends(refuse_proxy_loop)])


@app.exception_handler(PyMongoError)
async def database_error(_: Request, exc: PyMongoError):
    logger.error(f"MongoDB error: {exc}")
    return JSONResponse({"detail": "Notiser är inte tillgängliga just nu"}, 503)


# --- Cache ---
CACHE_TTL = {
    "marathon-table": 300,
    "top-scorers": 300,
    "ads": 3600,
    "seasons": 3600,
    "divisions": 3600,
    "news": 120,
    "blog": 600,
    "stats": 300,
}
CACHE_MAX_ENTRIES = 300
STALE_RETRY = 30  # seconds between attempts while old data is served because the source is down
_cache: dict[str, tuple[float, any]] = {}

SOURCE_DOWN = "Datakällan svarar inte just nu. Försök igen om en stund."


def _cache_key(path: str, params: dict = None) -> str:
    raw = path + (json.dumps(params, sort_keys=True) if params else "")
    return hashlib.md5(raw.encode()).hexdigest()


def _get_ttl(path: str) -> int:
    for key, ttl in CACHE_TTL.items():
        if key in path:
            return ttl
    return 300


async def call_upstream(method: str, path: str, token: str = "", timeout: float = 10.0, **kwargs) -> httpx.Response:
    """Call the data source. Raises a readable 503 if it cannot be reached or does not answer with JSON."""
    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            headers={"X-Fotbollsliv-Proxy": "1"},
            cookies={"session_token": token} if token else None,
        ) as c:
            resp = await c.request(method, f"{UPSTREAM_API}{path}", **kwargs)
        if resp.status_code >= 500:
            raise ValueError(f"HTTP {resp.status_code}: {resp.text[:200]}")
        resp.json()  # A parked or sleeping site answers with an HTML page
    except (httpx.HTTPError, ValueError) as e:
        logger.warning(f"Data source failed on {method} {path}: {e!r}")
        raise HTTPException(503, SOURCE_DOWN)
    return resp


def error_detail(resp: httpx.Response, fallback: str) -> str:
    """The data source's own error message. Validation errors are lists, which the app cannot show."""
    detail = resp.json().get("detail")
    return detail if isinstance(detail, str) else fallback


async def proxy_get(path: str, params: dict = None):
    """Proxy GET with cache. Keeps serving the last known data while the source is down."""
    key = _cache_key(path, params)
    ttl = _get_ttl(path)
    cached = _cache.get(key)
    if cached and time.time() - cached[0] < ttl:
        return cached[1]

    try:
        resp = await call_upstream("GET", path, timeout=15.0, params=params)
        if resp.status_code != 200:
            raise HTTPException(resp.status_code, error_detail(resp, SOURCE_DOWN))
        cached_at, data = time.time(), resp.json()
    except HTTPException:
        if not cached:
            raise
        cached_at, data = time.time() - ttl + STALE_RETRY, cached[1]

    if key not in _cache and len(_cache) >= CACHE_MAX_ENTRIES:
        _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
    _cache[key] = (cached_at, data)
    return data


async def fetch_all_teams(season: int):
    """Fetch all teams with pagination"""
    first = await proxy_get("/marathon-table", {"season": season, "per_page": 200, "page": 1})
    entries = list(first.get("entries", []))  # Copy: the original list is the cached first page
    total = first.get("total", 0)
    page = 2
    while len(entries) < total:
        data = await proxy_get("/marathon-table", {"season": season, "per_page": 200, "page": page})
        batch = data.get("entries", [])
        if not batch:
            break
        entries.extend(batch)
        page += 1
    return entries, total


async def has_played_matches(season: int) -> bool:
    try:
        first = await proxy_get("/marathon-table", {"season": season, "per_page": 200, "page": 1})
    except HTTPException:
        return False
    return any(e.get("matches_played") for e in first.get("entries", []))


async def load_seasons() -> dict:
    """All seasons, and the latest one in which matches have been played."""
    now = datetime.now(timezone.utc)
    try:
        data = await proxy_get("/seasons")
    except HTTPException:
        # The season starts around April
        return {"seasons": [now.year, now.year - 1], "default_season": now.year if now.month >= 4 else now.year - 1}

    seasons = sorted({*data.get("seasons", []), now.year}, reverse=True)
    for season in seasons[:2]:
        if await has_played_matches(season):
            return {"seasons": seasons, "default_season": season}
    return {"seasons": seasons, "default_season": seasons[0]}


async def season_param(season: Optional[int] = Query(None)) -> int:
    return season if season is not None else (await load_seasons())["default_season"]


def normalize_name(name: str) -> str:
    """"Malmö" can be written with one or two characters for the ö. Make them compare equal."""
    return unicodedata.normalize("NFC", name).lower()


# --- Data endpoints ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "3.0.0"}


@api_router.get("/marathon-table")
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    params = {"page": page, "per_page": per_page, "season": season}
    if division:
        params["division"] = division
    return await proxy_get("/marathon-table", params)


@api_router.get("/top-scorers")
async def get_top_scorers(division: Optional[str] = None, season: int = Depends(season_param)):
    params: dict = {"season": season, "limit": 2000}
    if division:
        params["division"] = division
    data = await proxy_get("/top-scorers", params)
    # Compute accurate stats from ALL players
    players = data.get("players", [])
    unique_teams = set(p.get("team_name", "") for p in players)
    unique_divs = set(p.get("division", "") for p in players)
    total_goals = sum(p.get("goals", 0) for p in players)
    data["computed_stats"] = {
        "total_scorers": len(players),
        "total_goals": total_goals,
        "unique_teams": len(unique_teams),
        "divisions": len(unique_divs),
    }
    return data


@api_router.get("/ads")
async def get_ads():
    return await proxy_get("/ads")


@api_router.get("/seasons")
async def get_seasons():
    return await load_seasons()


@api_router.get("/divisions")
async def get_divisions(season: int = Depends(season_param)):
    return await proxy_get("/divisions", {"season": season})


@api_router.get("/news")
async def get_news():
    return await proxy_get("/news")


@api_router.get("/blog")
async def get_blog():
    return await proxy_get("/blog")


@api_router.get("/stats")
async def get_stats(season: int = Depends(season_param)):
    entries, total_teams = await fetch_all_teams(season)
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

    # Get unique divisions
    divisions = list(set(e.get("division", "") for e in entries if e.get("division")))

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
        "total_teams": total_teams,
        "total_goals": total_goals,
        "total_matches": total_matches,
        "divisions": len(divisions),
        "division_names": sorted(divisions),
        "division_counts": division_counts,
        "season_started": total_matches > 0,
        "top_team": safe_team(top_team),
        "most_goals_team": safe_team(most_goals_team),
        "best_defense_team": safe_team(best_defense_team),
        "best_goal_diff_team": safe_team(best_goal_diff_team),
        "best_win_pct_team": safe_team(best_win_pct_team),
        "week": week,
        "weekly_team": safe_team(weekly_team),
    }


@api_router.get("/teams-list")
async def get_teams_list(season: int = Depends(season_param)):
    entries, _ = await fetch_all_teams(season)
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/search-teams")
async def search_teams(
    q: str = Query(..., min_length=2),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    entries, _ = await fetch_all_teams(season)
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


@api_router.get("/team")
async def get_team(name: str = Query(...), season: int = Depends(season_param)):
    entries, _ = await fetch_all_teams(season)
    return {"team": find_team(entries, name), "season": season}


@api_router.get("/compare-teams")
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: int = Depends(season_param)):
    entries, _ = await fetch_all_teams(season)
    return {"team1": find_team(entries, team1), "team2": find_team(entries, team2), "season": season}


# --- Auth (proxied to fotbollsliv.com) ---

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


@api_router.post("/auth/login")
async def login(request: LoginRequest):
    resp = await call_upstream("POST", "/auth/login", json={"email": request.email, "password": request.password})
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, error_detail(resp, "Inloggning misslyckades"))

    data = resp.json()
    # Extract session_token from upstream cookies
    session_token = None
    for cookie_name, cookie_value in resp.cookies.items():
        if cookie_name == "session_token":
            session_token = cookie_value

    return {**data, "session_token": session_token}


@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    resp = await call_upstream(
        "POST", "/auth/register", json={"email": request.email, "password": request.password, "name": request.name}
    )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, error_detail(resp, "Registrering misslyckades"))
    return resp.json()


@api_router.get("/auth/me")
async def get_me(request: Request):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    resp = await call_upstream("GET", "/auth/me", token)
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, "Ej inloggad")
    return resp.json()


# --- Follow teams (proxied to fotbollsliv.com) ---

@api_router.get("/user/followed-teams")
async def get_followed_teams(request: Request):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    resp = await call_upstream("GET", "/user/followed-teams", token)
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, "Kunde inte hämta följda lag")
    return resp.json()


class FollowTeamRequest(BaseModel):
    team_id: str


@api_router.post("/user/follow-team")
async def follow_team(request: Request, body: FollowTeamRequest):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    resp = await call_upstream("POST", "/user/follow-team", token, json={"team_id": body.team_id})
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, error_detail(resp, "Kunde inte följa laget"))
    return resp.json()


@api_router.post("/user/unfollow-team")
async def unfollow_team(request: Request, body: FollowTeamRequest):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    resp = await call_upstream("POST", "/user/unfollow-team", token, json={"team_id": body.team_id})
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, error_detail(resp, "Kunde inte sluta följa laget"))
    return resp.json()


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

    season = datetime.now(timezone.utc).year
    entries, _ = await fetch_all_teams(season)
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
    season = datetime.now(timezone.utc).year
    entries, _ = await fetch_all_teams(season)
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
