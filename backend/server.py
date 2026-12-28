"""The server: the API that the site and the apps use, and the admin panel. Start it with: uvicorn server:app"""
import logging
import math
import random
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pymongo.errors import PyMongoError
from starlette.middleware.cors import CORSMiddleware

import accounts
import admin
import admin_content
import automation
import content
import news
import notifications
import sharing
from config import CORS_ORIGINS, CRON_SECRET, STOCKHOLM
from content import default_season, divisions_of, get_entries, make_team_id, normalize_name, season_param
from database import find_db, get_db, mongo_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(f"Seasons: {sorted(content.current.seasons)}")
    if mongo_client is None:
        logger.warning("MONGO_URL is not set: accounts, notifications and the admin panel are disabled")
    if not CRON_SECRET:
        logger.warning("CRON_SECRET is not set: the automations are disabled")
    yield
    if mongo_client is not None:
        await mongo_client.close()


app = FastAPI(title="Fotbollsliv API", lifespan=lifespan)
api_router = APIRouter(prefix="/api", dependencies=[Depends(content.fresh_content)])


@app.exception_handler(PyMongoError)
async def database_error(request: Request, exc: PyMongoError):
    logger.error(f"MongoDB error: {exc}")
    text = "Databasen svarar inte just nu. Försök igen om en stund."
    if request.url.path.startswith("/admin"):
        return admin.render("error.html", 503, title="Panelen är nere", text=text)
    return JSONResponse({"detail": text}, 503)


@app.exception_handler(admin.PanelError)
async def panel_error(_: Request, exc: admin.PanelError):
    return admin.render("error.html", exc.status_code, title=exc.title, text=exc.text)


def cache_in_cdn(response: Response):
    """Lets a CDN in front of the server, such as Vercel's, give the same answer to everybody for a minute, and after
    that for ten more while it asks for a new one. Changes in the admin panel are visible within a few minutes."""
    response.headers["Cache-Control"] = "public, max-age=0, s-maxage=60, stale-while-revalidate=600"


def cache_news_in_cdn(response: Response):
    """The sites are not asked more often than this anyway"""
    response.headers["Cache-Control"] = f"public, max-age=0, s-maxage={news.NEWS_TTL}"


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
async def get_top_scorers(
    division: Optional[str] = None,
    limit: Optional[int] = Query(None, ge=1),
    season: int = Depends(season_param)
):
    players = get_entries("players", season, division)
    return {
        "players": players[:limit],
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
    return {"ads": [
        {"id": ad["_id"], "image_url": ad["image_url"], "link_url": ad["link_url"]}
        for ad in content.current.ads if content.is_shown(ad)
    ]}


@api_router.get("/images/{image_id}")
async def get_image(image_id: str, db=Depends(get_db)):
    """The pictures that are uploaded in the admin panel. A new picture gets a new address."""
    image = await db["images"].find_one({"_id": image_id})
    if not image:
        raise HTTPException(404, "Bilden finns inte")
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"}
    return Response(image["data"], media_type=image["type"], headers=headers)


@api_router.get("/seasons", dependencies=[Depends(cache_in_cdn)])
async def get_seasons():
    return {"seasons": sorted(content.current.seasons, reverse=True), "default_season": default_season()}


@api_router.get("/divisions", dependencies=[Depends(cache_in_cdn)])
async def get_divisions(season: int = Depends(season_param)):
    return {
        "divisions": divisions_of(get_entries("teams", season)),
        "scorer_divisions": divisions_of(get_entries("players", season)),
        "multipliers": content.current.multipliers,
    }


@api_router.get("/news", dependencies=[Depends(cache_news_in_cdn)])
async def get_news(db=Depends(find_db)):
    found = await news.read_news(db) or await news.ask_the_sites()
    if not found:
        raise HTTPException(503, "Nyheterna går inte att hämta just nu. Försök igen om en stund.")
    return found


@api_router.get("/blog", dependencies=[Depends(cache_in_cdn)])
async def get_blog():
    posts = [post for post in content.current.posts if content.is_published(post)]
    return {"posts": [
        {"id": post["_id"], **{key: post[key] for key in ("title", "excerpt", "content", "category")},
         "published_at": post["published_at"].astimezone(STOCKHOLM)}  # The app shows the date
        for post in sorted(posts, key=lambda post: post["published_at"], reverse=True)
    ]}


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

    # The team that has climbed the most since last year
    climbers = [e for e in entries if e["last_rank"] and e["last_rank"] > e["rank"] and e["matches_played"] > 5]
    climber = max(climbers, key=lambda e: e["last_rank"] - e["rank"], default=None)

    # Same random team for everyone, all week
    year, week, _ = datetime.now(timezone.utc).isocalendar()
    by_name = sorted(entries, key=lambda e: e.get("team_name", ""))
    weekly_team = random.Random(f"{year}-{week}").choice(by_name) if by_name else None

    divisions = divisions_of(entries)

    def safe_team(t):
        if not t:
            return None
        return {
            "team_id": t.get("team_id"),
            "team_name": t.get("team_name"),
            "colors": t.get("colors"),
            "rank": t.get("rank"),
            "last_rank": t.get("last_rank"),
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
        "climber": safe_team(climber),
        "week": week,
        "weekly_team": safe_team(weekly_team),
        "sources": content.current.seasons[season]["sources"] if season in content.current.seasons else [],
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
    """"name" can also be the id of the team"""
    for e in entries:
        if e["team_id"] == make_team_id(name):
            return e
    raise HTTPException(404, f"Lag '{name}' hittades inte")


@api_router.get("/team", dependencies=[Depends(cache_in_cdn)])
async def get_team(name: str = Query(...), season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    return {"team": find_team(entries, name), "season": season}


@api_router.get("/teams", dependencies=[Depends(cache_in_cdn)])
async def get_teams(ids: str = Query(..., max_length=5000)):
    """Some teams, best first, each as it was in the latest season it has: /teams?ids=aik,hammarby-if"""
    teams = [content.latest_entry(team_id) for team_id in dict.fromkeys(ids.split(","))]
    found = [{**team, "season": season} for season, team in filter(None, teams)]
    return {"teams": sorted(found, key=lambda team: (-team["season"], team["rank"]))}


@api_router.get("/teams/{team_id}", dependencies=[Depends(cache_in_cdn)])
async def get_team_page(team_id: str, season: Optional[int] = None):
    """Everything on the page of a team. Without a season: the latest one that the team has."""
    team_id = content.find_team_id(team_id)
    if team_id is None:
        raise HTTPException(404, "Laget finns inte")
    if season is None:
        season, _ = content.latest_entry(team_id)
    entries = get_entries("teams", season)
    team = find_team(entries, team_id)
    position = entries.index(team)
    first = max(0, min(position - 2, len(entries) - 5))  # Five teams, with this one in the middle if possible

    in_county = [e for e in entries if e["county"] and e["county"] == team["county"]]
    best_in_county = in_county[:3] if team in in_county[:3] else [*in_county[:3], team]

    order = list(content.MULTIPLIERS)
    beaten = Counter(
        e["division"] for e in entries[position + 1:] if order.index(e["division"]) < order.index(team["division"])
    )
    highest = min(beaten, key=order.index, default=None)

    history = [
        {**{key: e[key] for key in ("rank", "division", "league_group", "matches_played", "points", "weighted_points")},
         "season": year, "total": len(content.get_entries("teams", year))}
        for year in sorted(content.current.seasons, reverse=True)
        for e in get_entries("teams", year) if e["team_id"] == team_id
    ]
    return {
        "season": season,
        "team": team,
        "total": len(entries),
        "neighbours": entries[first:first + 5],
        "county": {"teams": best_in_county, "total": len(in_county), "rank": in_county.index(team) + 1}
        if in_county else None,
        # Teams in a higher division that this one is ahead of: the best thing a small club can read about itself
        "ahead_of": {"division": highest, "teams": beaten[highest]} if highest else None,
        "history": [year for year in history if year["matches_played"]],
        "scorers": [player for player in get_entries("players", season) if player["team_id"] == team_id],
    }


@api_router.get("/compare-teams", dependencies=[Depends(cache_in_cdn)])
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    return {"team1": find_team(entries, team1), "team2": find_team(entries, team2), "season": season}


for router in (
    api_router, accounts.router, notifications.router, automation.router, sharing.router, admin.router,
    admin_content.router,
):
    app.include_router(router)
app.mount("/admin/static", admin.static_files)


@app.api_route("/admin/{path:path}", methods=["GET", "POST"], include_in_schema=False)
async def unknown_page(path: str):
    if not path:
        return RedirectResponse("/admin")
    raise admin.PanelError(404, "Sidan finns inte", "Kontrollera adressen, eller gå till översikten.")


app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
