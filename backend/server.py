from fastapi import FastAPI, APIRouter, Query, HTTPException, Request
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import httpx
import time
import hashlib
import json
from pathlib import Path
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

UPSTREAM_API = "https://www.fotbollsliv.com/api"

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'fotbollsliv')]

app = FastAPI(title="Fotbollsliv API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --- Cache ---
# TTL i sekunder per endpoint-typ
CACHE_TTL = {
    "marathon-table": 300,   # 5 min — tabelldata ändras sällan
    "top-scorers": 300,      # 5 min
    "ads": 3600,             # 1 timme
    "seasons": 3600,         # 1 timme
    "divisions": 3600,       # 1 timme
    "news": 120,             # 2 min — nyheter uppdateras oftare
    "blog": 600,             # 10 min
    "stats": 300,            # 5 min
}
_cache: dict[str, tuple[float, any]] = {}


def _cache_key(path: str, params: dict = None) -> str:
    raw = path + (json.dumps(params, sort_keys=True) if params else "")
    return hashlib.md5(raw.encode()).hexdigest()


def _get_ttl(path: str) -> int:
    for key, ttl in CACHE_TTL.items():
        if key in path:
            return ttl
    return 300


# --- Proxy helper med cache ---
async def proxy_get(path: str, params: dict = None):
    """Proxy GET request to upstream fotbollsliv.com API with in-memory cache"""
    key = _cache_key(path, params)
    ttl = _get_ttl(path)

    # Kolla cache
    if key in _cache:
        cached_at, data = _cache[key]
        age = time.time() - cached_at
        if age < ttl:
            logger.debug(f"CACHE HIT: {path} (ålder: {age:.0f}s)")
            return data

    # Cache miss — hämta från upstream
    url = f"{UPSTREAM_API}{path}"
    async with httpx.AsyncClient(timeout=15.0) as client_http:
        resp = await client_http.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    _cache[key] = (time.time(), data)
    logger.info(f"CACHE MISS: {path} — hämtade från upstream, TTL {ttl}s")
    return data


# --- Data endpoints (proxied from fotbollsliv.com) ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "2.0.0"}


@api_router.get("/marathon-table")
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    division: Optional[str] = None,
    season: int = Query(2025)
):
    params = {"page": page, "per_page": per_page, "season": season}
    if division:
        params["division"] = division
    return await proxy_get("/marathon-table", params)


@api_router.get("/top-scorers")
async def get_top_scorers(
    division: Optional[str] = None,
    season: int = Query(2025)
):
    params = {"season": season}
    if division:
        params["division"] = division
    return await proxy_get("/top-scorers", params)


@api_router.get("/ads")
async def get_ads():
    return await proxy_get("/ads")


@api_router.get("/seasons")
async def get_seasons():
    return await proxy_get("/seasons")


@api_router.get("/divisions")
async def get_divisions(season: int = Query(2025)):
    return await proxy_get("/divisions", {"season": season})


@api_router.get("/news")
async def get_news():
    return await proxy_get("/news")


@api_router.get("/blog")
async def get_blog():
    return await proxy_get("/blog")


async def fetch_all_teams(season: int):
    """Fetch all teams with pagination (max 200 per page from upstream)"""
    first = await proxy_get("/marathon-table", {"season": season, "per_page": 200, "page": 1})
    entries = first.get("entries", [])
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


@api_router.get("/stats")
async def get_stats(season: int = Query(2025)):
    """Aggregate stats from marathon table data"""
    entries, total_teams = await fetch_all_teams(season)

    total_goals = sum(e.get("goals_for", 0) for e in entries)
    total_matches = sum(e.get("matches_played", 0) for e in entries) // 2

    return {
        "total_teams": total_teams,
        "total_goals": total_goals,
        "total_matches": total_matches,
        "divisions": 6,
        "season_started": total_matches > 0,
    }


# --- Custom endpoints (our own features) ---

@api_router.get("/teams-list")
async def get_teams_list(season: int = Query(2025)):
    """Get all team names for comparison feature"""
    entries, _ = await fetch_all_teams(season)
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/search-teams")
async def search_teams(
    q: str = Query(..., min_length=2),
    season: int = Query(2025)
):
    """Search teams by name"""
    entries, _ = await fetch_all_teams(season)
    query = q.lower()
    results = [e for e in entries if query in e["team_name"].lower()]
    return {"results": results[:20], "total": len(results), "query": q}
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/compare-teams")
async def compare_teams(
    team1: str = Query(...),
    team2: str = Query(...),
    season: int = Query(2025)
):
    """Compare two teams side by side"""
    entries, _ = await fetch_all_teams(season)

    def find_team(name: str):
        for e in entries:
            if e["team_name"].lower() == name.lower():
                return e
        return None

    t1 = find_team(team1)
    t2 = find_team(team2)
    if not t1:
        raise HTTPException(status_code=404, detail=f"Lag '{team1}' hittades inte")
    if not t2:
        raise HTTPException(status_code=404, detail=f"Lag '{team2}' hittades inte")

    return {"team1": t1, "team2": t2, "season": season}


# --- Auth (local MongoDB) ---

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


@api_router.post("/auth/login")
async def login(request: LoginRequest):
    user = await db.users.find_one({"email": request.email}, {"_id": 0, "user_id": 1, "email": 1, "name": 1, "password": 1})
    if not user or user.get("password") != request.password:
        raise HTTPException(status_code=401, detail="Felaktig e-post eller lösenord")
    return {
        "message": "Inloggning lyckades",
        "user": {"email": user["email"], "name": user.get("name", "")}
    }


@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    existing = await db.users.find_one({"email": request.email})
    if existing:
        raise HTTPException(status_code=400, detail="E-postadressen är redan registrerad")
    user_doc = {
        "email": request.email,
        "password": request.password,
        "name": request.name,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user_doc)
    return {
        "message": "Registrering lyckades",
        "user": {"email": request.email, "name": request.name}
    }


app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
