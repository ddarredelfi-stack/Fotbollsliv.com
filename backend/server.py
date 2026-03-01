from fastapi import FastAPI, APIRouter, Query, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, timezone

from team_data import (
    MARATHON_TABLE_2025, MARATHON_TABLE_2026,
    TOP_SCORERS_2025, DIVISIONS,
)

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'fotbollsliv')]

# Create the main app
app = FastAPI(title="Fotbollsliv API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Data Models ---
class TeamEntry(BaseModel):
    rank: int
    display_rank: int
    team_id: str
    team_name: str
    team_short: str
    county: str
    league_group: str
    division: str
    matches_played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    weighted_points: float

class PlayerEntry(BaseModel):
    rank: int
    player_name: str
    team_name: str
    division: str
    goals: int
    matches: int
    weighted_goals: float
    multiplier: float

class MarathonTableResponse(BaseModel):
    entries: List[TeamEntry]
    total: int
    page: int
    per_page: int
    total_pages: int
    season: int
    divisions: List[str]

class TopScorersResponse(BaseModel):
    players: List[PlayerEntry]
    total: int
    divisions: List[str]
    season: int
    total_goals: int
    unique_teams: int

class Ad(BaseModel):
    id: str
    title: str
    description: str
    image_url: str
    link_url: str
    position: str
    active: bool

class AdsResponse(BaseModel):
    ads: List[Ad]

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    username: Optional[str] = None

class UserResponse(BaseModel):
    id: str
    email: str
    username: Optional[str] = None

# Annonser
ADS_DATA = [
    {
        "id": "1",
        "title": "Vampli",
        "description": "Annons från Vampli",
        "image_url": "https://cdn.builder.io/api/v1/image/assets/3da89019870a49229571fcc94bc93265/1c13808b0453c94b9ecc322faae3fa222ec45ec6",
        "link_url": "https://vampli.com/",
        "position": "banner",
        "active": True
    },
]

logger.info(f"Loaded {len(MARATHON_TABLE_2025)} teams for 2025, {len(MARATHON_TABLE_2026)} teams for 2026, {len(TOP_SCORERS_2025)} top scorers")

# --- API Endpoints ---

@api_router.get("/")
async def root():
    return {"message": "Fotbollsliv API", "version": "2.0.0"}

@api_router.get("/marathon-table", response_model=MarathonTableResponse)
async def get_marathon_table(
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    division: Optional[str] = None,
    season: int = Query(2025)
):
    if season == 2026:
        data = MARATHON_TABLE_2026
    else:
        data = MARATHON_TABLE_2025

    filtered_data = data
    if division:
        filtered_data = [t for t in data if t["division"] == division]

    # Already sorted by weighted_points in team_data module
    total = len(filtered_data)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    page_data = filtered_data[start:end]

    entries = []
    for idx, team in enumerate(page_data):
        entries.append(TeamEntry(
            rank=start + idx + 1,
            display_rank=start + idx + 1,
            team_id=str(start + idx + 1),
            team_name=team["team_name"],
            team_short=team["team_short"],
            county=team["county"],
            league_group=team["division"],
            division=team["division"],
            matches_played=team["matches_played"],
            wins=team["wins"],
            draws=team["draws"],
            losses=team["losses"],
            goals_for=team["goals_for"],
            goals_against=team["goals_against"],
            goal_difference=team["goal_difference"],
            points=team["points"],
            weighted_points=team["weighted_points"]
        ))

    return MarathonTableResponse(
        entries=entries,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages,
        season=season,
        divisions=DIVISIONS
    )

@api_router.get("/top-scorers", response_model=TopScorersResponse)
async def get_top_scorers(
    division: Optional[str] = None,
    season: int = Query(2025)
):
    if season == 2026:
        return TopScorersResponse(
            players=[], total=0, divisions=DIVISIONS,
            season=season, total_goals=0, unique_teams=0
        )

    filtered = TOP_SCORERS_2025
    if division:
        filtered = [p for p in TOP_SCORERS_2025 if p["division"] == division]

    players = [
        PlayerEntry(
            rank=idx + 1,
            player_name=p["player_name"],
            team_name=p["team_name"],
            division=p["division"],
            goals=p["goals"],
            matches=p["matches"],
            weighted_goals=p["weighted_goals"],
            multiplier=p["multiplier"]
        )
        for idx, p in enumerate(filtered)
    ]

    total_goals = sum(p["goals"] for p in filtered)
    unique_teams = len(set(p["team_name"] for p in filtered))

    return TopScorersResponse(
        players=players, total=len(players), divisions=DIVISIONS,
        season=season, total_goals=total_goals, unique_teams=unique_teams
    )

@api_router.get("/ads", response_model=AdsResponse)
async def get_ads():
    ads = [Ad(**ad) for ad in ADS_DATA if ad.get("active", True)]
    return AdsResponse(ads=ads)

@api_router.get("/seasons")
async def get_seasons():
    return {
        "seasons": [2026, 2025, 2024, 2023, 2022, 2021, 2020],
        "current_season": 2025,
        "upcoming_season": 2026
    }

@api_router.get("/stats")
async def get_stats(season: int = Query(2025)):
    if season == 2026:
        return {
            "total_teams": len(MARATHON_TABLE_2026),
            "total_goals": 0,
            "total_matches": 0,
            "divisions": 6,
            "season_started": False
        }
    total_goals = sum(t["goals_for"] for t in MARATHON_TABLE_2025)
    total_matches = sum(t["matches_played"] for t in MARATHON_TABLE_2025) // 2
    return {
        "total_teams": len(MARATHON_TABLE_2025),
        "total_goals": total_goals,
        "total_matches": total_matches,
        "divisions": 6,
        "season_started": True
    }

@api_router.get("/compare-teams")
async def compare_teams(
    team1: str = Query(...),
    team2: str = Query(...),
    season: int = Query(2025)
):
    data = MARATHON_TABLE_2026 if season == 2026 else MARATHON_TABLE_2025

    def find_team(name: str):
        for t in data:
            if t["team_name"].lower() == name.lower():
                return t
        return None

    t1 = find_team(team1)
    t2 = find_team(team2)
    if not t1:
        raise HTTPException(status_code=404, detail=f"Lag '{team1}' hittades inte")
    if not t2:
        raise HTTPException(status_code=404, detail=f"Lag '{team2}' hittades inte")

    return {"team1": t1, "team2": t2, "season": season}

@api_router.get("/teams-list")
async def get_teams_list(season: int = Query(2025)):
    data = MARATHON_TABLE_2026 if season == 2026 else MARATHON_TABLE_2025
    teams = sorted([t["team_name"] for t in data])
    return {"teams": teams, "season": season}

@api_router.post("/auth/login")
async def login(request: LoginRequest):
    user = await db.users.find_one({"email": request.email})
    if not user or user.get("password") != request.password:
        raise HTTPException(status_code=401, detail="Felaktig e-post eller lösenord")
    return {
        "message": "Inloggning lyckades",
        "user": UserResponse(id=str(user["_id"]), email=user["email"], username=user.get("username"))
    }

@api_router.post("/auth/register")
async def register(request: RegisterRequest):
    existing = await db.users.find_one({"email": request.email})
    if existing:
        raise HTTPException(status_code=400, detail="E-postadressen är redan registrerad")
    user_doc = {
        "email": request.email,
        "password": request.password,
        "username": request.username,
        "created_at": datetime.now(timezone.utc)
    }
    result = await db.users.insert_one(user_doc)
    return {
        "message": "Registrering lyckades",
        "user": UserResponse(id=str(result.inserted_id), email=request.email, username=request.username)
    }

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
