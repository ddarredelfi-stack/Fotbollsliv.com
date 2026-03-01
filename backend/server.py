from fastapi import FastAPI, APIRouter, Query, HTTPException, Request
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import httpx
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


# --- Proxy helper ---
async def proxy_get(path: str, params: dict = None):
    """Proxy GET request to upstream fotbollsliv.com API"""
    url = f"{UPSTREAM_API}{path}"
    async with httpx.AsyncClient(timeout=15.0) as client_http:
        resp = await client_http.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


# --- Data endpoints (proxied from fotbollsliv.com) ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "2.0.0"}


@api_router.get("/marathon-table")
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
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


@api_router.get("/stats")
async def get_stats(season: int = Query(2025)):
    """Aggregate stats from marathon table data"""
    data = await proxy_get("/marathon-table", {"season": season, "per_page": 1})
    total_teams = data.get("total", 0)

    all_data = await proxy_get("/marathon-table", {"season": season, "per_page": total_teams})
    entries = all_data.get("entries", [])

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
    data = await proxy_get("/marathon-table", {"season": season, "per_page": 1})
    total = data.get("total", 0)
    all_data = await proxy_get("/marathon-table", {"season": season, "per_page": total})
    entries = all_data.get("entries", [])
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/compare-teams")
async def compare_teams(
    team1: str = Query(...),
    team2: str = Query(...),
    season: int = Query(2025)
):
    """Compare two teams side by side"""
    data = await proxy_get("/marathon-table", {"season": season, "per_page": 1})
    total = data.get("total", 0)
    all_data = await proxy_get("/marathon-table", {"season": season, "per_page": total})
    entries = all_data.get("entries", [])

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
