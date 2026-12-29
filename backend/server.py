"""The server: the API that the site and the apps use, and the admin panel. Start it with: uvicorn server:app"""
import logging
import math
import random
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from itertools import combinations
from typing import List, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pymongo.errors import PyMongoError
from starlette.middleware.cors import CORSMiddleware

import accounts
import admin
import admin_content
import admin_teams
import automation
import content
import news
import notifications
import sharing
import shirts
from clubs import distance, is_about_the_leagues
from config import CORS_ORIGINS, CRON_SECRET, STOCKHOLM
from content import brief, default_season, divisions_of, get_entries, make_team_id, plain, season_param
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


@api_router.get("/measuring", dependencies=[Depends(cache_in_cdn)])
async def get_measuring():
    """May the site ask to count the visits, and what counts them?"""
    return content.current.measuring


@api_router.get("/seasons", dependencies=[Depends(cache_in_cdn)])
async def get_seasons():
    return {"seasons": sorted(content.current.seasons, reverse=True), "default_season": default_season()}


@api_router.get("/divisions", dependencies=[Depends(cache_in_cdn)])
async def get_divisions(season: int = Depends(season_param)):
    return {
        "divisions": divisions_of(get_entries("teams", season)),
        "scorer_divisions": divisions_of(get_entries("players", season)),
        "multipliers": content.current.multipliers_for(season),
    }


@api_router.get("/news", dependencies=[Depends(cache_news_in_cdn)])
async def get_news(db=Depends(find_db)):
    found = await news.read_news(db) or await news.ask_the_sites(db)
    if not found:
        raise HTTPException(503, "Nyheterna går inte att hämta just nu. Försök igen om en stund.")
    answer = content.with_teams(found["items"], lambda item: item["title"])
    ours = [item for item in answer["items"] if item["teams"] or is_about_the_leagues(item["title"])]
    return {**found, "items": ours[:news.SHOWN], "teams": answer["teams"]}


@api_router.get("/blog", dependencies=[Depends(cache_in_cdn)])
async def get_blog():
    found = content.with_teams(content.published_posts(), content.text_of_post)
    return {"teams": found["teams"], "posts": [
        {"id": post["_id"], **{key: post[key] for key in ("title", "excerpt", "content", "category", "teams")},
         "published_at": post["published_at"].astimezone(STOCKHOLM)}  # The app shows the date
        for post in sorted(found["items"], key=lambda post: post["published_at"], reverse=True)
    ]}


def position_of(team: dict) -> Optional[List[float]]:
    return content.current.facts.get(team["team_id"], {}).get("position")


def find_derby(teams: List[dict]) -> List[dict]:
    """Two neighbours with as few places as possible between them"""
    pairs = [(other["rank"] - team["rank"], team, other) for team, other in combinations(filter(position_of, teams), 2)
             if distance(position_of(team), position_of(other)) < 15 and not content.is_same_club(team, other)]
    _, *derby = min(pairs, key=lambda pair: (pair[0], pair[1]["rank"]), default=(0,))
    return derby


@api_router.get("/stats", dependencies=[Depends(cache_in_cdn)])
async def get_stats(season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    played = [e for e in entries if e["matches_played"]]
    more_than_a_few = [e for e in played if e["matches_played"] > 5]
    climbers = [e for e in more_than_a_few if e["last_rank"] and e["last_rank"] > e["rank"]]

    winners = {}  # The best team in each county
    for e in filter(lambda e: e["county"], played):
        winners.setdefault(e["county"], e)

    # Same random team for everyone, all week
    year, week, _ = datetime.now(timezone.utc).isocalendar()
    by_name = sorted(entries, key=lambda e: e["team_name"])

    return {
        "total_teams": len(entries),
        "total_goals": sum(e["goals_for"] for e in entries),
        "total_matches": sum(e["matches_played"] for e in entries) // 2,
        "division_names": divisions_of(entries),
        "division_counts": Counter(e["division"] for e in entries),
        "season_started": bool(played),
        "most_goals_team": max(played, key=lambda e: e["goals_for"], default=None),
        "best_defense_team": min(played, key=lambda e: e["goals_against"], default=None),
        "best_goal_diff_team": max(played, key=lambda e: e["goal_difference"], default=None),
        "best_win_pct_team": max(more_than_a_few, key=lambda e: e["wins"] / e["matches_played"], default=None),
        # The teams that have climbed the most since last year
        "climbers": sorted(climbers, key=lambda e: e["rank"] - e["last_rank"])[:3],
        "derby": find_derby(played[:20]),
        "county_winners": [{**brief(e), "county": county} for county, e in winners.items()],
        "week": week,
        "weekly_team": random.Random(f"{year}-{week}").choice(by_name) if by_name else None,
        "sources": content.current.seasons[season]["sources"] if season in content.current.seasons else [],
    }


@api_router.get("/teams-list", dependencies=[Depends(cache_in_cdn)])
async def get_teams_list(season: int = Depends(season_param)):
    """Every team in the ranking, with only what it takes to show the shirts"""
    return {"teams": [brief(team) for team in get_entries("teams", season)], "season": season}


def how_well(team: dict, query: str) -> int:
    """How well a team fits what somebody searches for, where 0 is best. The last number is for the teams that do not."""
    name, short_name, town = (plain(team[key] or "") for key in ("team_name", "short_name", "town"))
    fits = [short_name.startswith(query), name.startswith(query), any(word.startswith(query) for word in name.split()),
            town.startswith(query), query in name, True]
    return fits.index(True)


@api_router.get("/search-teams", dependencies=[Depends(cache_in_cdn)])
async def search_teams(
    q: str = Query(..., min_length=1, max_length=100),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    """By name or town, the best match first"""
    query = plain(q.strip())
    found = [(how_well(team, query), team["rank"], team) for team in get_entries("teams", season, division)]
    results = [team for fit, _, team in sorted(found, key=lambda each: each[:2]) if fit < 5] if query else []
    return {"results": results[:20], "total": len(results), "query": q}


def find_team(entries: List[dict], name: str) -> dict:
    """"name" can also be the id of the team"""
    for e in entries:
        if e["team_id"] == make_team_id(name) or plain(e["team_name"]) == plain(name):
            return e
    raise HTTPException(404, f"Lag '{name}' hittades inte")


@api_router.get("/team", dependencies=[Depends(cache_in_cdn)])
async def get_team(name: str = Query(...), season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    return {"team": find_team(entries, name), "season": season}


@api_router.get("/teams", dependencies=[Depends(cache_in_cdn)])
async def get_teams(ids: str = Query(..., max_length=5000)):
    """Some teams, best first, each as it was in the latest season it has: /teams?ids=aik,hammarby-if. With "look" a
    browser can draw the shirt by itself, see static/shirt.js."""
    teams = [content.latest_entry(team_id) for team_id in dict.fromkeys(ids.split(","))]
    found = [{**team, "season": season, "look": shirts.shirt_of(team)} for season, team in filter(None, teams)]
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
    here = position_of(team)
    nearby = [{**e, "distance": round(distance(here, position_of(e)))} for e in entries
              if here and e is not team and position_of(e)]

    order = list(content.MULTIPLIERS)
    beaten = Counter(
        e["division"] for e in entries[position + 1:] if order.index(e["division"]) < order.index(team["division"])
    )
    highest = min(beaten, key=order.index, default=None)

    history = []
    for year in sorted(content.current.seasons, reverse=True):
        teams = [e for e in get_entries("teams", year) if e["matches_played"]]
        then = next((e for e in teams if e["team_id"] == team_id), None)
        keys = ("rank", "division", "league_group", "wins", "draws", "losses", "points", "weighted_points", "shirt")
        if teams:
            history.append({"season": year, "total": len(teams), **{key: then and then[key] for key in keys}})
    return {
        "season": season,
        "team": team,
        "total": len(entries),
        "arena": content.current.facts.get(team_id, {}).get("arena"),
        "neighbours": entries[first:first + 5],
        "county": {"total": len(in_county), "rank": in_county.index(team) + 1} if in_county else None,
        "nearby": sorted(nearby, key=lambda e: (e["distance"], e["rank"]))[:4],
        # Teams in a higher division that this one is ahead of: the best thing a small club can read about itself
        "ahead_of": {"division": highest, "teams": beaten[highest]} if highest else None,
        "history": history,  # Without a rank for the years when the team was not in the table
        "scorers": [player for player in get_entries("players", season) if player["team_id"] == team_id],
    }


@api_router.get("/compare-teams", dependencies=[Depends(cache_in_cdn)])
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: Optional[int] = None):
    """Without a season: the latest one that both teams have been in"""
    ids = {make_team_id(team1), make_team_id(team2)}
    if season is None:
        season = next((year for year in content.latest_seasons()
                       if ids <= {team["team_id"] for team in get_entries("teams", year)}), default_season())
    entries = get_entries("teams", season)
    return {"team1": find_team(entries, team1), "team2": find_team(entries, team2), "season": season}


for router in (
    api_router, accounts.router, notifications.router, automation.router, sharing.router, shirts.router,
    admin.router, admin_teams.router, admin_content.router,
):
    app.include_router(router)
app.mount("/admin/static", admin.static_files)


@app.api_route("/admin/{path:path}", methods=["GET", "POST"], include_in_schema=False)
async def unknown_page(path: str):
    if not path:
        return RedirectResponse("/admin")
    raise admin.PanelError(404, "Sidan finns inte", "Kontrollera adressen, eller gå till översikten.")


app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
