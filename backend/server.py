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
import admin_clubs
import admin_content
import admin_google
import admin_social
import admin_seasons
import admin_teams
import automation
import content
import groups
import news
import notifications
import season_change
import sharing
import shirts
import social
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


@app.exception_handler(automation.SeasonLocked)
async def season_locked(_: Request, exc: automation.SeasonLocked):
    return admin.render("error.html", 409, title="Säsongen är låst", text=str(exc))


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
    """The teams that wait for a number are last. They are not in the total."""
    teams = get_entries("teams", season, division)
    waiting = sum(not team["rank"] for team in teams)
    return {
        "entries": teams[(page - 1) * per_page:page * per_page],
        "total": len(teams) - waiting,
        "waiting": waiting,
        "is_over": content.current.is_over(season),
        "start": season_change.next_start(season),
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
    """Every page asks for this, so it also says what a visitor can do with an account. "moved" has the teams that
    somebody can have begun to follow when they had another id."""
    return {"seasons": sorted(content.shown_seasons(), reverse=True), "default_season": default_season(),
            "moved": content.current.register.moved(), "can_log_in": content.current.can_log_in,
            "can_register": content.current.can_register}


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


def find_derby(teams: List[dict]) -> List[dict]:
    """Two rivals with as few places as possible between them"""
    return list(min(content.find_rivals(teams), default=(),
                    key=lambda pair: (pair[1]["rank"] - pair[0]["rank"], pair[0]["rank"])))


def find_weekly_team(teams: List[dict]) -> dict:
    """The same random team for everybody, all week. It has a number."""
    year, week, _ = datetime.now(timezone.utc).isocalendar()
    by_name = sorted(teams, key=lambda team: team["team_name"])
    order = random.Random(f"{year}-{week}").sample(by_name, len(by_name))
    return {"week": week, "weekly_team": next((team for team in order if team["rank"]), None)}


@api_router.get("/stats", dependencies=[Depends(cache_in_cdn)])
async def get_stats(season: int = Depends(season_param)):
    entries = get_entries("teams", season)
    played = [e for e in entries if e["matches_played"]]
    more_than_a_few = [e for e in played if e["matches_played"] > content.ENOUGH]

    winners = {}  # The best team in each county
    for e in filter(lambda e: e["county"], played):
        winners.setdefault(e["county"], e)

    return {
        "season": season,
        "is_over": content.current.is_over(season),
        "total_teams": len(entries),
        "total_goals": sum(e["goals_for"] for e in entries),
        "total_matches": sum(e["matches_played"] for e in entries) // 2,
        "division_names": divisions_of(entries),
        "division_counts": Counter(e["division"] for e in entries),
        "season_started": bool(played),
        # Some of the teams that wait for a number, when others have got theirs
        "waiting": [brief(e) for e in entries if not e["rank"]][:5] if played else [],
        "most_goals_team": max(played, key=lambda e: e["goals_for"], default=None),
        "best_defense_team": min(played, key=lambda e: e["goals_against"], default=None),
        "best_goal_diff_team": max(played, key=lambda e: e["goal_difference"], default=None),
        "best_win_pct_team": max(more_than_a_few, key=lambda e: e["wins"] / e["matches_played"], default=None),
        # The teams that have climbed the most since last year
        "climbers": content.find_climbers(more_than_a_few)[:3],
        "derby": find_derby(played[:20]),
        "county_winners": [{**brief(e), "county": county} for county, e in winners.items()],
        **find_weekly_team(entries),
        "sources": content.current.seasons[season]["sources"] if season in content.current.seasons else [],
    }


@api_router.get("/teams-list", dependencies=[Depends(cache_in_cdn)])
async def get_teams_list(season: int = Depends(season_param)):
    """Every team that has a number, with only what it takes to show the shirts"""
    return {"teams": [brief(team) for team in get_entries("teams", season) if team["rank"]], "season": season}


def how_well(team: dict, query: str) -> int:
    """How well a team fits what somebody searches for, where 0 is best. The last number is for the teams that do not."""
    name, short_name, town = (plain(team[key] or "") for key in ("team_name", "short_name", "town"))
    fits = [short_name.startswith(query), name.startswith(query), any(word.startswith(query) for word in name.split()),
            town.startswith(query), query in name, True]
    return fits.index(True)


def latest_name(team_id: str) -> str:
    """Also one that begins next season. Empty if it is what the results say."""
    return content.current.facts.get(team_id, {}).get("name") or content.current.register.names_of(team_id)[-1].name


def with_other_name(team: dict, query: str) -> Optional[dict]:
    """The team, if it is an old name that fits, or one that it got after this season"""
    names = [name.name for name in content.current.register.former(team["team_id"])]
    found = next((name for name in [latest_name(team["team_id"]), *names] if f" {query}" in f" {plain(name)}"), None)
    return found and ({**team, "former": found} if found in names else team)


@api_router.get("/search-teams", dependencies=[Depends(cache_in_cdn)])
async def search_teams(
    q: str = Query(..., min_length=1, max_length=100),
    division: Optional[str] = None,
    season: int = Depends(season_param)
):
    """By name or town, the best match first, and then the teams that have it in other seasons"""
    query, teams = plain(q.strip()), get_entries("teams", season, division)
    if not query:
        return {"results": [], "total": 0, "query": q}
    found = sorted(((how_well(team, query), team) for team in teams), key=lambda each: (each[0], content.by_rank(each[1])))
    results = [team for fit, team in found if fit < 5]
    results += filter(None, (with_other_name(team, query) for fit, team in found if fit == 5))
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
    team_ids = map(content.current.register.followed_as, ids.split(","))
    teams = [content.latest_entry(team_id) for team_id in dict.fromkeys(team_ids)]
    found = [{**team, "season": season, "look": shirts.shirt_of(team), "start": season_change.next_start_of(team, season)}
             for season, team in filter(None, teams)]
    return {"teams": sorted(found, key=lambda team: (-team["season"], content.by_rank(team)))}


def about_the_club(team: dict, season: int) -> dict:
    """What it has been called before, and the clubs that it belongs together with. Most teams have nothing of this."""
    register, team_id = content.current.register, team["team_id"]

    def other(link: dict, key: str) -> Optional[dict]:
        found = content.latest_entry(link[key])
        return found and {"team_id": found[1]["team_id"], "team_name": found[1]["team_name"], "season": link["season"]}

    former = [{"name": name.name, "until": name.until} for name in register.former(team_id) if name.until < season]
    joined = sorted(filter(None, (other(link, "old") for link in register.joined(team_id))),
                    key=lambda club: (-club["season"], club["team_name"]))
    merged, latest = register.merged.get(team_id), register.names_of(team_id)[-1]
    about = {
        "former": former, "joined": joined,
        "merged": other(merged, "new") if merged and merged["season"] > season else None,
        # If it has another name now than in the latest season that it was in the table
        "renamed": {"name": latest_name(team_id), "season": latest.since}
        if (latest.since or 0) > season else None,
    }
    return {key: value for key, value in about.items() if value}


def year_by_year(team: dict) -> List[dict]:
    """Without a rank for the years when the team was not in the table, or if it has not played yet. A club that has gone
    into this one can have its years here too. "name" is what it was called then, if that was something else."""
    keys = ("rank", "division", "league_group", "wins", "draws", "losses", "points", "weighted_points", "shirt")
    register, history = content.current.register, []
    merged = register.merged.get(team["team_id"])
    others = {register.now(link["old"]): link["season"] for link in register.joined(team["team_id"]) if link["years"]}
    for year in sorted(content.shown_seasons(), reverse=True):
        teams = [e for e in get_entries("teams", year) if e["rank"]]
        found = [e for e in teams if e["team_id"] == team["team_id"] or others.get(e["team_id"], year) > year]
        if not found and merged and merged["season"] < year:
            continue  # There was no such club that year
        for then in found or [{}] if teams else []:
            name = {"name": then["team_name"]} if then and then["team_name"] != team["team_name"] else {}
            history.append({"season": year, "total": len(teams), **name, **{key: then.get(key) for key in keys}})
    return history


@api_router.get("/teams/{team_id}", dependencies=[Depends(cache_in_cdn)])
async def get_team_page(team_id: str, season: Optional[int] = None):
    """Everything on the page of a team. Without a season: the latest one that the team has."""
    team_id = content.find_team_id(team_id)
    latest = team_id and content.latest_entry(team_id)
    if not latest:
        raise HTTPException(404, "Laget finns inte")
    season = latest[0] if season is None else await season_param(season)
    entries = get_entries("teams", season)
    team = find_team(entries, team_id)
    ranked = [e for e in entries if e["rank"]]
    position = ranked.index(team) if team["rank"] else len(ranked)
    first = max(0, min(position - 2, len(ranked) - 5))  # Five teams, with this one in the middle if possible

    in_county = [e for e in entries if e["county"] and e["county"] == team["county"]]
    here = content.position_of(team)
    nearby = [{**e, "distance": round(distance(here, content.position_of(e)))} for e in entries
              if here and e is not team and content.position_of(e)]

    order = list(content.MULTIPLIERS)
    beaten = Counter(
        e["division"] for e in ranked[position + 1:] if order.index(e["division"]) < order.index(team["division"])
    )
    highest = min(beaten, key=order.index, default=None)

    return {
        "season": season,
        "team": team,
        **about_the_club(team, season),
        "total": len(ranked),
        "waiting": len(entries) - len(ranked),
        "is_over": content.current.is_over(season),
        "start": season_change.next_start_of(team, season),
        "arena": content.current.facts.get(team_id, {}).get("arena"),
        "neighbours": ranked[first:first + 5] if team["rank"] else [],
        "county": {"total": len(in_county), "rank": in_county.index(team) + 1 if team["rank"] else None}
        if in_county else None,
        "nearby": sorted(nearby, key=lambda e: (e["distance"], content.by_rank(e)))[:4],
        # Teams in a higher division that this one is ahead of: the best thing a small club can read about itself
        "ahead_of": {"division": highest, "teams": beaten[highest]} if highest else None,
        "history": year_by_year(team),
        "scorers": [player for player in get_entries("players", season) if player["team_id"] == team_id],
        "pages": groups.pages_about(team, season),
    }


@api_router.get("/series/{slug}", dependencies=[Depends(cache_in_cdn)])
async def get_series_page(slug: str):
    """Everything on the page of a series in one season"""
    found = groups.find_series(slug)
    if not found:
        raise HTTPException(404, "Serien finns inte")
    return groups.series_page(found)


@api_router.get("/counties/{slug}", dependencies=[Depends(cache_in_cdn)])
async def get_county_page(slug: str):
    if slug not in groups.counties():
        raise HTTPException(404, "Länet har ingen egen sida")
    return groups.county_page(slug)


@api_router.get("/derbies", dependencies=[Depends(cache_in_cdn)])
async def get_derbies():
    """All of them in the latest season, the ones with the best teams first"""
    season = default_season()
    return {"season": season, "derbies": groups.derbies_in(season)}


@api_router.get("/derbies/{slug}", dependencies=[Depends(cache_in_cdn)])
async def get_derby_page(slug: str):
    """If the two teams are not in the same series any more there is only "compare", with their ids"""
    page = groups.derby_page(slug)
    if not page:
        raise HTTPException(404, "Derbyt finns inte")
    return page


@api_router.get("/compare-teams", dependencies=[Depends(cache_in_cdn)])
async def compare_teams(team1: str = Query(...), team2: str = Query(...), season: Optional[int] = None):
    """Without a season: the latest one in which both teams have played"""
    ids = {make_team_id(team1), make_team_id(team2)}
    if season is None:
        season = next((year for year in content.latest_seasons()
                       if ids <= {team["team_id"] for team in get_entries("teams", year) if team["rank"]}), default_season())
    else:
        season = await season_param(season)
    entries = get_entries("teams", season)
    one, other = find_team(entries, team1), find_team(entries, team2)
    derby = groups.derby_address(one["team_id"], other["team_id"])
    return {
        "team1": one, "team2": other, "season": season,
        # The page about the two of them, if there is one
        "derby": derby if derby in [each["slug"] for each in groups.derbies_in(default_season())] else None,
    }


for router in (
    api_router, accounts.router, notifications.router, automation.router, sharing.router, shirts.router,
    social.router, admin.router, admin_seasons.router, admin_teams.router, admin_clubs.router, admin_content.router,
    admin_social.router, admin_google.router,
):
    app.include_router(router)
app.mount("/admin/static", admin.static_files)


@app.api_route("/admin/{path:path}", methods=["GET", "POST"], include_in_schema=False)
async def unknown_page(path: str):
    if not path:
        return RedirectResponse("/admin")
    raise admin.PanelError(404, "Sidan finns inte", "Kontrollera adressen, eller gå till översikten.")


app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
