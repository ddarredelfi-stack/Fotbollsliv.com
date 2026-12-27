"""
A stand-in for the data source (https://www.fotbollsliv.com/api). All numbers are made up.

The tests use it, and it makes it possible to run the app locally while the real source is down:

    uvicorn --app-dir tests fake_source:app --port 8002
    UPSTREAM_API_URL=http://localhost:8002/api uvicorn server:app --port 8001
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Cookie, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

import team_data

app = FastAPI(title="Fake data source")

THIS_YEAR = datetime.now(timezone.utc).year
PLAYED_SEASON = 2025

tables: dict[int, list[dict]] = {}
team_ids: dict[str, str] = {}  # A team keeps its id from season to season
users: dict[str, dict] = {}
sessions: dict[str, str] = {}


def _table(teams: list[dict]) -> list[dict]:
    # The real source has no team_short
    return [
        {
            **{k: v for k, v in team.items() if k != "team_short"},
            "rank": i,
            "display_rank": i,
            "team_id": team_ids.setdefault(team["team_name"], f"team_{len(team_ids) + 1:04d}"),
            "league_group": team["division"],
        }
        for i, team in enumerate(teams, 1)
    ]


def reset():
    """2025 is finished, this year's season has not started. About as many teams as the real source."""
    division_5 = [
        {
            "team_name": f"Testlag {n:03d}", "division": "Division 5", "county": "Testlän", "matches_played": 20,
            "wins": 2, "draws": 1, "losses": 17, "goals_for": 15, "goals_against": 60, "goal_difference": -45,
            "points": 7, "weighted_points": 5.6,
        }
        for n in range(1, 701)
    ]
    tables[PLAYED_SEASON] = _table(team_data.MARATHON_TABLE_2025 + division_5)
    tables[THIS_YEAR] = _table(team_data.MARATHON_TABLE_2026)
    users.clear()
    sessions.clear()


reset()


@app.post("/test/play")
def play(team_id: str, season: int = THIS_YEAR):
    """Let a team win a match"""
    team = next(t for t in tables[season] if t["team_id"] == team_id)
    team["matches_played"] += 1
    team["wins"] += 1
    return team


# --- Data ---

@app.get("/api/seasons")
def seasons():
    return {"seasons": sorted({THIS_YEAR, PLAYED_SEASON, 2024, 2023, 2022, 2021, 2020}, reverse=True)}


@app.get("/api/marathon-table")
def marathon_table(page: int = 1, per_page: int = 50, division: Optional[str] = None, season: int = PLAYED_SEASON):
    teams = [t for t in tables.get(season, []) if not division or t["division"] == division]
    start = (page - 1) * per_page
    return {
        "entries": teams[start:start + per_page],
        "total": len(teams),
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, -(-len(teams) // per_page)),
        "season": season,
    }


@app.get("/api/top-scorers")
def top_scorers(season: int = PLAYED_SEASON, division: Optional[str] = None, limit: int = 100):
    base = team_data.TOP_SCORERS_2025 if season == PLAYED_SEASON else []
    players = [
        {
            **p,
            "player_name": f"{p['player_name']} {copy}".strip(),
            "rank": len(base) * n + p["rank"],
            "league_group": p["division"],
            "season": season,
        }
        for n, copy in enumerate(["", "II", "III", "IV", "V"])
        for p in base
    ]
    players = [p for p in players if not division or p["division"] == division][:limit]
    return {"players": players, "total": len(players)}


@app.get("/api/divisions")
def divisions(season: int = PLAYED_SEASON):
    return {"divisions": team_data.DIVISIONS}


@app.get("/api/ads")
def ads():
    return {"ads": []}


@app.get("/api/news")
def news():
    now = datetime.now(timezone.utc)
    sources = ["Fotbolldirekt", "SVT Fotboll", "Bollsvenskan"]
    return {
        "items": [
            {
                "id": f"n{i}", "title": f"Testnyhet {i}", "link": "https://example.com", "source": source,
                "summary": "Sammanfattning", "published": (now - timedelta(hours=i)).isoformat(),
            }
            for i, source in enumerate(sources, 1)
        ],
        "sources": [{"name": source} for source in sources],
        "cached_at": now.isoformat(),
    }


@app.get("/api/blog")
def blog():
    return {
        "posts": [
            {
                "id": "b1", "title": "Testinlägg ett", "excerpt": "Ingress", "content": "Brödtext",
                "category": "Nyheter", "published_at": "2026-12-01T10:00:00Z",
            }
        ]
    }


# --- Accounts ---

class Login(BaseModel):
    email: str
    password: str


class Register(Login):
    password: str = Field(min_length=6)
    name: str


class Team(BaseModel):
    team_id: str


def public(user: dict) -> dict:
    return {k: v for k, v in user.items() if k != "password"}


def current_user(session_token: Optional[str]) -> dict:
    if session_token not in sessions:
        raise HTTPException(401, "Ej inloggad")
    return users[sessions[session_token]]


@app.post("/api/auth/register")
def register(body: Register):
    if body.email in users:
        raise HTTPException(400, "E-postadressen är redan registrerad")
    users[body.email] = {"user_id": uuid.uuid4().hex, **body.model_dump(), "followed_teams": []}
    return {"user": public(users[body.email])}


@app.post("/api/auth/login")
def login(body: Login, response: Response):
    user = users.get(body.email)
    if not user or user["password"] != body.password:
        raise HTTPException(401, "Fel e-post eller lösenord")
    token = uuid.uuid4().hex
    sessions[token] = body.email
    response.set_cookie("session_token", token, httponly=True)
    return {"user": public(user)}


@app.get("/api/auth/me")
def me(session_token: Optional[str] = Cookie(None)):
    return public(current_user(session_token))


@app.get("/api/user/followed-teams")
def followed_teams(session_token: Optional[str] = Cookie(None)):
    return {"followed_teams": current_user(session_token)["followed_teams"]}


@app.post("/api/user/follow-team")
def follow_team(body: Team, session_token: Optional[str] = Cookie(None)):
    followed = current_user(session_token)["followed_teams"]
    if body.team_id not in followed:
        followed.append(body.team_id)
    return {"followed_teams": followed}


@app.post("/api/user/unfollow-team")
def unfollow_team(body: Team, session_token: Optional[str] = Cookie(None)):
    followed = current_user(session_token)["followed_teams"]
    if body.team_id in followed:
        followed.remove(body.team_id)
    return {"followed_teams": followed}
