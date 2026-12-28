"""The parts of the admin panel for what visitors read: the tables, the news, the blog and the ads"""
import difflib
import re
import secrets
from datetime import date, datetime
from typing import Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, Form, UploadFile

import automation
import colors
import content
import news
from admin import Panel, PanelError, find_missing, get_panel, only_from_the_panel, when
from automation import JOBS, get_state
from config import STOCKHOLM
from content import make_team_id
from database import now_utc

router = APIRouter(prefix="/admin", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])

COUNTIES = [
    "Blekinge", "Dalarna", "Gotland", "Gävleborg", "Halland", "Jämtland", "Jönköping", "Kalmar", "Kronoberg",
    "Norrbotten", "Skåne", "Stockholm", "Södermanland", "Uppsala", "Värmland", "Västerbotten", "Västernorrland",
    "Västmanland", "Västra Götaland", "Örebro", "Östergötland",
]
IMAGES = "/api/images/"  # The addresses of the pictures that are uploaded here
IMAGE_MAX_BYTES = 2_000_000


def is_web_address(url: str) -> bool:
    """The app opens the address, so it must not be a script"""
    try:
        parts = urlsplit(url)
    except ValueError:  # For example https://[
        return False
    return parts.scheme == "https" and "." in parts.netloc and not any(character.isspace() for character in url)


# --- Tables ---

def find_season(season: int) -> dict:
    if season not in content.current.results:
        raise PanelError(404, "Säsongen finns inte", f"Det finns inga tabeller för {season}.")
    return content.current.results[season]


@router.get("/tabeller")
async def seasons(panel: Panel = Depends(get_panel)):
    rows = [{
        "season": season, "teams": len(results["teams"]),
        "matches": sum(automation.played(team) for team in results["teams"]) // 2,
        "updated_at": results.get("updated_at"), "updated_by": results.get("updated_by"),
    } for season, results in sorted(content.current.results.items(), reverse=True)]
    return await panel.page("seasons.html", "Tabeller", seasons=rows, shown=content.default_season(),
                            state=await get_state(panel.db, JOBS["tabeller"]))


@router.get("/tabeller/{season}")
async def season_page(season: int, panel: Panel = Depends(get_panel)):
    results, teams = find_season(season), content.get_entries("teams", season)
    divisions = {division: content.get_entries("teams", season, division) for division in content.divisions_of(teams)}
    old = panel.db["season_versions"].find({"season": season}, {"results": 0})
    return await panel.page(
        "season.html", "Tabeller", f"Säsongen {season}", season=season, results=results, teams=teams,
        divisions=divisions, players=content.get_entries("players", season),
        matches=sum(team["matches_played"] for team in teams) // 2,
        missing={what: [team for team in teams if team["team_name"] in names]
                 for what, names in find_missing(season).items()},
        versions=await old.sort("replaced_at", -1).to_list(),
    )


def find_team(season: int, team_id: str) -> dict:
    find_season(season)
    for team in content.get_entries("teams", season):
        if team["team_id"] == team_id:
            return team
    raise PanelError(404, "Laget finns inte", f"Laget finns inte i tabellerna för {season}.")


@router.get("/tabeller/{season}/lag/{team_id}")
async def team_page(season: int, team_id: str, panel: Panel = Depends(get_panel)):
    team = find_team(season, team_id)
    here = {other["team_name"] for other in content.get_entries("teams", season)}
    other_names = sorted({other["team_name"] for year in content.current.seasons if year != season
                          for other in content.get_entries("teams", year)} - here)
    is_known = any(other["team_id"] == team_id for year in content.current.seasons if year < season
                   for other in content.get_entries("teams", year))
    return await panel.page(
        "team.html", "Tabeller", team["team_name"], season=season, team=team, counties=COUNTIES,
        other_names=other_names,
        similar=[] if is_known else difflib.get_close_matches(team["team_name"], other_names, 3, 0.65),
    )


@router.post("/tabeller/{season}/lag/{team_id}")
async def save_team(season: int, team_id: str, name: str = Form("", max_length=60), county: str = Form(""),
                    color: str = Form(""), stripes: str = Form(""), panel: Panel = Depends(get_panel)):
    team, name = find_team(season, team_id), " ".join(name.split())
    here = f"/admin/tabeller/{season}/lag/{team_id}"
    if not make_team_id(name) or "/" in name:  # The slash is between the clubs of a player with two
        return panel.go(here, "Fyll i lagets namn.")
    if county not in COUNTIES:
        return panel.go(here, "Välj ett län.")
    ids = {other["team_id"] for other in content.get_entries("teams", season)} - {team_id}
    if make_team_id(name) in ids:
        return panel.go(here, f"Det finns redan ett lag som heter {name} i tabellerna för {season}.")
    chosen = [color or team["colors"][0], stripes or team["colors"][1]]
    if not all(re.fullmatch("#[0-9a-f]{6}", one) for one in chosen):
        return panel.go(here, "Välj två färger.")
    await save_colors(panel, team_id, name, chosen)
    if (name, county) != (team["team_name"], team["county"]):
        await automation.edit_team(panel.db, season, team["team_name"], name, county, panel.user["name"])
    return panel.go(f"/admin/tabeller/{season}", f"{name} är sparat, och kommer ihåg nästa gång tabellerna hämtas.")


async def save_colors(panel: Panel, team_id: str, name: str, chosen: list):
    """The id follows the name, so a team with a new name takes its colours along"""
    known, new_id = content.current.colors, make_team_id(name)
    is_changed = chosen != known.get(team_id, colors.UNKNOWN)
    if is_changed or (team_id in known and new_id not in known):
        await panel.db["settings"].update_one({"_id": "site"}, {"$set": {f"colors.{new_id}": chosen}}, upsert=True)
        await content.content_changed(panel.db)
    if is_changed:
        await panel.log(f"{name} har fått nya färger på sin halsduk")


@router.post("/tabeller/{season}/tillbaka/{version_id}")
async def undo(season: int, version_id: str, panel: Panel = Depends(get_panel)):
    if not await automation.undo(panel.db, version_id, panel.user["name"]):
        return panel.go(f"/admin/tabeller/{season}", "Versionen finns inte längre.")
    return panel.go(f"/admin/tabeller/{season}", "Den äldre versionen visas nu, tills Wikipedia har något nytt.")


# --- News ---

@router.get("/nyheter")
async def news_page(panel: Panel = Depends(get_panel)):
    state = await get_state(panel.db, JOBS["nyheter"])
    return await panel.page(
        "news.html", "Nyheter", sources=news.get_sources(), state=state,
        reports={source["name"]: source for source in state["sources"]},
        articles=await panel.db["news"].find({}).sort("published", -1).limit(60).to_list(),
    )


async def save_sources(panel: Panel, sources: list, what: str):
    await panel.db["settings"].update_one({"_id": "site"}, {"$set": {"news_sources": sources}}, upsert=True)
    await panel.log(what)
    return panel.go("/admin/nyheter", f"{what}.")


@router.post("/nyheter/kallor")
async def add_source(name: str = Form("", max_length=40), url: str = Form("", max_length=300),
                     panel: Panel = Depends(get_panel)):
    name, url, sources = " ".join(name.split()), url.strip(), news.get_sources()
    if not name or not is_web_address(url):
        return panel.go("/admin/nyheter", "Fyll i ett namn och en adress som börjar med https://")
    if any(source["name"].lower() == name.lower() for source in sources):
        return panel.go("/admin/nyheter", f"{name} finns redan bland källorna.")
    source = {"name": name, "url": url, "on": True}
    articles = (await news.fetch_feeds([source]))[name]
    if isinstance(articles, Exception) or not articles:
        return panel.go("/admin/nyheter", "Det finns inget nyhetsflöde (RSS) på den adressen. Inget är sparat.")
    await news.save_news(panel.db, articles)
    return await save_sources(panel, [*sources, source], f"{name} är en ny nyhetskälla")


@router.post("/nyheter/kallor/{action}")
async def change_source(action: str, name: str = Form(), panel: Panel = Depends(get_panel)):
    sources = news.get_sources()
    if action == "ta-bort":
        return await save_sources(panel, [s for s in sources if s["name"] != name], f"{name} är borttagen")
    on = action == "pa"
    changed = [{**source, "on": on} if source["name"] == name else source for source in sources]
    return await save_sources(panel, changed, f"{name} är {'på' if on else 'avstängd'}")


@router.post("/nyheter/artikel")
async def hide_article(article_id: str = Form(), hidden: bool = Form(), panel: Panel = Depends(get_panel)):
    article = await panel.db["news"].find_one_and_update({"_id": article_id}, {"$set": {"hidden": hidden}})
    if not article:
        return panel.go("/admin/nyheter", "Artikeln finns inte längre.")
    await panel.log(f"Artikeln ”{article['title']}” {'är dold' if hidden else 'visas igen'}")
    return panel.go("/admin/nyheter", "Artikeln är dold." if hidden else "Artikeln visas igen.")


# --- The blog ---

def post_status(post: dict) -> tuple[str, str]:
    if post["draft"]:
        return "Utkast", "muted"
    if content.is_published(post):
        return "Publicerad", "ok"
    return f"Publiceras {when(post['published_at'])}", "neutral"


@router.get("/blogg")
async def posts(panel: Panel = Depends(get_panel)):
    found = await panel.db["posts"].find({}).sort("published_at", -1).to_list()
    return await panel.page("posts.html", "Blogg", posts=[{**post, "status": post_status(post)} for post in found])


NEW_POST = {"_id": "", "title": "", "excerpt": "", "content": "", "category": None, "draft": True, "published_at": None}


@router.get("/blogg/{post_id}")
async def post_page(post_id: str, panel: Panel = Depends(get_panel)):
    post = NEW_POST if post_id == "nytt" else await panel.db["posts"].find_one({"_id": post_id})
    if not post:
        raise PanelError(404, "Inlägget finns inte", "Det kan ha tagits bort.")
    return await panel.page("post.html", "Blogg", post["title"] or "Nytt inlägg", post=post, error="",
                            status_now=post_status(post) if post["_id"] else None)


@router.post("/blogg/{post_id}")
async def save_post(post_id: str, title: str = Form("", max_length=150), excerpt: str = Form("", max_length=400),
                    text: str = Form("", max_length=50_000), category: str = Form("", max_length=40),
                    published_at: str = Form(""), action: str = Form(), panel: Panel = Depends(get_panel)):
    old = None if post_id == "nytt" else await panel.db["posts"].find_one({"_id": post_id})
    if post_id != "nytt" and not old:
        raise PanelError(404, "Inlägget finns inte", "Det kan ha tagits bort.")
    try:
        published = datetime.fromisoformat(published_at).replace(tzinfo=STOCKHOLM) if published_at else now_utc()
    except ValueError:
        published = now_utc()
    title = title.strip()
    post = {
        "_id": post_id if old else f"{make_team_id(title)[:60]}-{secrets.token_hex(3)}",
        "title": title, "excerpt": excerpt.strip(), "content": text.replace("\r\n", "\n").strip(),
        "category": category.strip() or None, "draft": action == "draft", "published_at": published,
        "changed_at": now_utc(), "changed_by": panel.user["name"],
    }
    if not title or not (post["draft"] or post["excerpt"] and post["content"]):
        return await panel.page(
            "post.html", "Blogg", title or "Nytt inlägg", 400, post={**post, "_id": old["_id"] if old else ""},
            status_now=post_status(old) if old else None,
            error="Fyll i rubrik, ingress och text innan du publicerar." if title else "Fyll i en rubrik.")
    await panel.db["posts"].replace_one({"_id": post["_id"]}, post, upsert=True)
    await content.content_changed(panel.db)
    status = post_status(post)[0].lower()
    await panel.log(f"Blogginlägget ”{title}”: {status}")
    return panel.go("/admin/blogg", f"”{title}” är sparat ({status}).")


@router.post("/blogg/{post_id}/ta-bort")
async def remove_post(post_id: str, panel: Panel = Depends(get_panel)):
    post = await panel.db["posts"].find_one_and_delete({"_id": post_id})
    if post:
        await content.content_changed(panel.db)
        await panel.log(f"Blogginlägget ”{post['title']}” är borttaget")
    return panel.go("/admin/blogg", "Inlägget är borttaget.")


# --- Ads ---

def ad_status(ad: dict) -> tuple[str, str]:
    today = now_utc().astimezone(STOCKHOLM).date().isoformat()
    if not ad["on"]:
        return "Avstängd", "muted"
    if ad["ends_on"] and ad["ends_on"] < today:
        return "Slut", "muted"
    if content.is_shown(ad):
        return "Visas", "ok"
    return f"Startar {ad['starts_on']}", "neutral"


@router.get("/annonser")
async def ads(panel: Panel = Depends(get_panel)):
    found = await panel.db["ads"].find({}).sort("created_at", -1).to_list()
    return await panel.page("ads.html", "Annonser", ads=[{**ad, "status": ad_status(ad)} for ad in found])


NEW_AD = {"_id": "", "name": "", "link_url": "", "image_url": "", "on": True, "starts_on": None, "ends_on": None}


@router.get("/annonser/{ad_id}")
async def ad_page(ad_id: str, panel: Panel = Depends(get_panel)):
    ad = NEW_AD if ad_id == "ny" else await panel.db["ads"].find_one({"_id": ad_id})
    if not ad:
        raise PanelError(404, "Annonsen finns inte", "Den kan ha tagits bort.")
    return await panel.page("ad.html", "Annonser", ad["name"] or "Ny annons", ad=ad, error="")


def image_type(data: bytes) -> Optional[str]:
    """From what the file has inside, whatever it is called"""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    starts = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF8": "image/gif"}
    return next((kind for start, kind in starts.items() if data.startswith(start)), None)


async def remove_image(db, url: str):
    if url.startswith(IMAGES):
        await db["images"].delete_one({"_id": url.removeprefix(IMAGES)})


def date_or_none(text: str) -> Optional[str]:
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


@router.post("/annonser/{ad_id}")
async def save_ad(ad_id: str, name: str = Form("", max_length=80), link_url: str = Form("", max_length=500),
                  image: Optional[UploadFile] = File(None), on: bool = Form(False), starts_on: str = Form(""),
                  ends_on: str = Form(""), panel: Panel = Depends(get_panel)):
    old = NEW_AD if ad_id == "ny" else await panel.db["ads"].find_one({"_id": ad_id})
    if not old:
        raise PanelError(404, "Annonsen finns inte", "Den kan ha tagits bort.")
    ad = {
        **old, "name": name.strip(), "link_url": link_url.strip(), "on": on,
        "starts_on": date_or_none(starts_on), "ends_on": date_or_none(ends_on),
    }
    data = await image.read(IMAGE_MAX_BYTES + 1) if image else b""
    error = ""
    if not ad["name"]:
        error = "Fyll i ett namn, så att du känner igen annonsen."
    elif not is_web_address(ad["link_url"]):
        error = "Länken måste börja med https://"
    elif len(data) > IMAGE_MAX_BYTES:
        error = "Bilden är för stor. Den får vara högst 2 MB."
    elif data and not image_type(data):
        error = "Bilden måste vara i formatet PNG, JPG, GIF eller WebP."
    elif not data and not ad["image_url"]:
        error = "Välj en bild."
    elif ad["starts_on"] and ad["ends_on"] and ad["ends_on"] < ad["starts_on"]:
        error = "Slutdatumet är före startdatumet."
    if error:
        return await panel.page("ad.html", "Annonser", ad["name"] or "Ny annons", 400, ad=ad, error=error)

    if data:
        image_id = secrets.token_urlsafe(12)
        await panel.db["images"].insert_one({"_id": image_id, "type": image_type(data), "data": data})
        ad["image_url"] = IMAGES + image_id
    if not ad["_id"]:
        ad |= {"_id": secrets.token_hex(6), "created_at": now_utc()}
    await panel.db["ads"].replace_one({"_id": ad["_id"]}, ad, upsert=True)
    if data:
        await remove_image(panel.db, old["image_url"])
    await content.content_changed(panel.db)
    status = ad_status(ad)[0].lower()
    await panel.log(f"Annonsen {ad['name']}: {status}")
    return panel.go("/admin/annonser", f"{ad['name']} är sparad ({status}).")


@router.post("/annonser/{ad_id}/ta-bort")
async def remove_ad(ad_id: str, panel: Panel = Depends(get_panel)):
    ad = await panel.db["ads"].find_one_and_delete({"_id": ad_id})
    if ad:
        await remove_image(panel.db, ad["image_url"])
        await content.content_changed(panel.db)
        await panel.log(f"Annonsen {ad['name']} är borttagen")
    return panel.go("/admin/annonser", "Annonsen är borttagen.")
