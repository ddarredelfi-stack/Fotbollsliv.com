from fastapi import FastAPI, APIRouter, Query, HTTPException, Request, Response
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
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

app = FastAPI(title="Fotbollsliv API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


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
_cache: dict[str, tuple[float, any]] = {}


def _cache_key(path: str, params: dict = None) -> str:
    raw = path + (json.dumps(params, sort_keys=True) if params else "")
    return hashlib.md5(raw.encode()).hexdigest()


def _get_ttl(path: str) -> int:
    for key, ttl in CACHE_TTL.items():
        if key in path:
            return ttl
    return 300


async def proxy_get(path: str, params: dict = None):
    """Proxy GET with cache"""
    key = _cache_key(path, params)
    ttl = _get_ttl(path)
    if key in _cache:
        cached_at, data = _cache[key]
        if time.time() - cached_at < ttl:
            return data

    url = f"{UPSTREAM_API}{path}"
    async with httpx.AsyncClient(timeout=15.0) as c:
        resp = await c.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
    _cache[key] = (time.time(), data)
    return data


async def fetch_all_teams(season: int):
    """Fetch all teams with pagination"""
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


# --- Data endpoints ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "3.0.0"}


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
async def get_top_scorers(division: Optional[str] = None, season: int = Query(2025)):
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
    }


@api_router.get("/teams-list")
async def get_teams_list(season: int = Query(2025)):
    entries, _ = await fetch_all_teams(season)
    teams = sorted([e["team_name"] for e in entries])
    return {"teams": teams, "season": season}


@api_router.get("/search-teams")
async def search_teams(q: str = Query(..., min_length=2), season: int = Query(2025)):
    entries, _ = await fetch_all_teams(season)
    query = q.lower()
    results = [e for e in entries if query in e["team_name"].lower()]
    return {"results": results[:20], "total": len(results), "query": q}


@api_router.get("/compare-teams")
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: int = Query(2025)):
    entries, _ = await fetch_all_teams(season)
    def find(name):
        for e in entries:
            if e["team_name"].lower() == name.lower():
                return e
        return None
    t1, t2 = find(team1), find(team2)
    if not t1:
        raise HTTPException(404, f"Lag '{team1}' hittades inte")
    if not t2:
        raise HTTPException(404, f"Lag '{team2}' hittades inte")
    return {"team1": t1, "team2": t2, "season": season}


# --- Auth (proxied to fotbollsliv.com) ---

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


@api_router.post("/auth/login")
async def login(request: LoginRequest, response: Response):
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.post(
            f"{UPSTREAM_API}/auth/login",
            json={"email": request.email, "password": request.password}
        )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, resp.json().get("detail", "Inloggning misslyckades"))

    data = resp.json()
    # Extract session_token from upstream cookies
    session_token = None
    for cookie_name, cookie_value in resp.cookies.items():
        if cookie_name == "session_token":
            session_token = cookie_value

    return {**data, "session_token": session_token}


@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.post(
            f"{UPSTREAM_API}/auth/register",
            json={"email": request.email, "password": request.password, "name": request.name}
        )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, resp.json().get("detail", "Registrering misslyckades"))
    return resp.json()


@api_router.get("/auth/me")
async def get_me(request: Request):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.get(
            f"{UPSTREAM_API}/auth/me",
            cookies={"session_token": token}
        )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, "Ej inloggad")
    return resp.json()


# --- Follow teams (proxied to fotbollsliv.com) ---

@api_router.get("/user/followed-teams")
async def get_followed_teams(request: Request):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.get(
            f"{UPSTREAM_API}/user/followed-teams",
            cookies={"session_token": token}
        )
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
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.post(
            f"{UPSTREAM_API}/user/follow-team",
            json={"team_id": body.team_id},
            cookies={"session_token": token}
        )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, resp.json().get("detail", "Kunde inte följa laget"))
    return resp.json()


@api_router.post("/user/unfollow-team")
async def unfollow_team(request: Request, body: FollowTeamRequest):
    token = request.headers.get("X-Session-Token", "")
    if not token:
        raise HTTPException(401, "Ej inloggad")
    async with httpx.AsyncClient(timeout=10.0) as c:
        resp = await c.post(
            f"{UPSTREAM_API}/user/unfollow-team",
            json={"team_id": body.team_id},
            cookies={"session_token": token}
        )
    if resp.status_code != 200:
        raise HTTPException(resp.status_code, resp.json().get("detail", "Kunde inte sluta följa laget"))
    return resp.json()


app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
