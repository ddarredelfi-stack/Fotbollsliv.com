"""The parts of the admin panel for what visitors read: the news, the blog and the ads"""
import secrets
from datetime import date, datetime
from typing import List, Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import HTMLResponse

import content
import news
from admin import Panel, PanelError, get_panel, is_on, latest_teams, only_from_the_panel
from automation import JOBS, get_state
from clubs import is_about_the_leagues
from config import STOCKHOLM
from content import make_team_id
from database import now_utc
from swedish import alphabetical, date_of, local, when

router = APIRouter(prefix="/admin", include_in_schema=False, dependencies=[Depends(only_from_the_panel)])

IMAGES = "/api/images/"  # The addresses of the pictures that are uploaded here
IMAGE_MAX_BYTES = 2_000_000


def is_web_address(url: str) -> bool:
    """The app opens the address, so it must not be a script"""
    try:
        parts = urlsplit(url)
    except ValueError:  # For example https://[
        return False
    return parts.scheme == "https" and "." in parts.netloc and not any(character.isspace() for character in url)


# --- News ---

@router.get("/nyheter")
async def news_page(panel: Panel = Depends(get_panel)):
    state = await get_state(panel.db, JOBS["nyheter"])
    reports, checked = {source["name"]: source for source in state["sources"]}, state["last_run"]

    def describe(source: dict) -> str:
        report = reports.get(source["name"])
        if not source["on"]:
            return "Avstängd"
        if report and report["silent_since"]:
            return f"Har inte svarat sedan {when(report['silent_since'])}"
        return f"Svarade {when(checked['started_at'])}" if report and checked else "Inte hämtad än"

    articles = await panel.db["news"].find({}).sort("published", -1).limit(60).to_list()
    found = content.with_teams(articles, lambda article: article["title"])
    return await panel.page(
        "news.html", "Nyheter", sources=[{**source, "text": describe(source)} for source in news.get_sources()],
        articles=[{**item, "shirt": found["teams"][item["teams"][0]]["shirt"] if item["teams"] else None,
                   "is_ours": bool(item["teams"]) or is_about_the_leagues(item["title"])} for item in found["items"]],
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
        return panel.go("/admin/nyheter", "Det finns inget nyhetsflöde på den adressen. Inget är sparat.")
    await news.save_news(panel.db, articles)
    return await save_sources(panel, [*sources, source], f"{name} är en ny nyhetskälla")


@router.post("/nyheter/kallor/ta-bort")
async def remove_source(name: str = Form(), panel: Panel = Depends(get_panel)):
    left = [source for source in news.get_sources() if source["name"] != name]
    return await save_sources(panel, left, f"{name} är borttagen")


@router.post("/nyheter/kallor/{state}")
async def switch_source(state: str, name: str = Form(), panel: Panel = Depends(get_panel)):
    on = is_on(state)
    changed = [{**source, "on": on} if source["name"] == name else source for source in news.get_sources()]
    return await save_sources(panel, changed, f"{name} är {'påslagen' if on else 'avstängd'}")


@router.post("/nyheter/artikel")
async def hide_article(article_id: str = Form(), hidden: bool = Form(), panel: Panel = Depends(get_panel)):
    article = await panel.db["news"].find_one_and_update({"_id": article_id}, {"$set": {"hidden": hidden}})
    if not article:
        return panel.go("/admin/nyheter", "Artikeln finns inte längre.")
    await panel.log(f"Artikeln ”{article['title']}” {'är dold' if hidden else 'visas igen'}")
    return panel.go("/admin/nyheter", "Artikeln är dold." if hidden else "Artikeln visas igen.")


# --- The blog ---

CATEGORIES = ("Analys", "Nyhet", "Historia")


def post_status(post: dict) -> tuple[str, str, str]:
    """A text, the colour of it and an icon"""
    if post["draft"]:
        return "Utkast", "warn", "pen"
    if content.is_published(post):
        return "På sajten", "ok", "check"
    return f"Kommer {when(post['published_at'])}", "", "clock"


def about(teams: List[dict]) -> dict[str, dict]:
    return {team["team_id"]: team for team in teams}


@router.get("/blogg")
async def posts(panel: Panel = Depends(get_panel)):
    found = await panel.db["posts"].find({}).sort("changed_at", -1).to_list()
    teams = content.with_teams(found, content.text_of_post)
    return await panel.page("posts.html", "Blogg", posts=[
        {**post, "status": post_status(post), "shirt": teams["teams"][post["teams"][0]]["shirt"] if post["teams"] else None}
        for post in teams["items"]
    ])


NEW_POST = {"_id": "", "title": "", "excerpt": "", "content": "", "category": "Analys", "team": "", "draft": True,
            "published_at": None}


async def show_post(panel: Panel, post: dict, old: Optional[dict], error: str = "") -> HTMLResponse:
    teams = sorted(latest_teams(), key=lambda team: alphabetical(team["team_name"]))
    chosen = about(teams).get(post.get("team") or "")
    return await panel.page(
        "post.html", "Blogg", (old or {}).get("title") or "Skriv en text", 400 if error else 200,
        back=("Blogg", "/admin/blogg"), post=post, is_new=not old, error=error, teams=teams, chosen=chosen,
        status_now=post_status(old) if old else None,
        categories=[(name, name) for name in dict.fromkeys([*CATEGORIES, post["category"] or "Analys"])],
    )


@router.get("/blogg/{post_id}")
async def post_page(post_id: str, panel: Panel = Depends(get_panel)):
    post = NEW_POST if post_id == "nytt" else await panel.db["posts"].find_one({"_id": post_id})
    if not post:
        raise PanelError(404, "Texten finns inte", "Den kan ha tagits bort.")
    return await show_post(panel, post, post if post["_id"] else None)


@router.post("/blogg/{post_id}")
async def save_post(post_id: str, title: str = Form("", max_length=150), excerpt: str = Form("", max_length=400),
                    text: str = Form("", max_length=50_000), category: str = Form("", max_length=40),
                    team: str = Form(""), published_at: str = Form(""), action: str = Form(),
                    panel: Panel = Depends(get_panel)):
    old = None if post_id == "nytt" else await panel.db["posts"].find_one({"_id": post_id})
    if post_id != "nytt" and not old:
        raise PanelError(404, "Texten finns inte", "Den kan ha tagits bort.")
    try:
        published = datetime.fromisoformat(published_at).replace(tzinfo=STOCKHOLM)
    except ValueError:  # Nothing is chosen
        published = None if action == "draft" else now_utc()
    title = " ".join(title.split())
    post = {
        "_id": post_id if old else f"{make_team_id(title)[:60]}-{secrets.token_hex(3)}",
        "title": title, "excerpt": excerpt.strip(), "content": text.replace("\r\n", "\n").strip(),
        "category": category.strip() or None, "team": team if team in about(latest_teams()) else None,
        "draft": action == "draft", "published_at": published, "changed_at": now_utc(),
        "changed_by": panel.user["name"],
    }
    if not title or not (post["draft"] or post["excerpt"] and post["content"]):
        return await show_post(panel, post, old, "Fyll i rubrik, ingress och text innan du publicerar." if title
                               else "Fyll i en rubrik.")
    await panel.db["posts"].replace_one({"_id": post["_id"]}, post, upsert=True)
    await content.content_changed(panel.db)
    what = f"Texten ”{title}” " + ("är sparad som utkast" if post["draft"] else "är publicerad"
                                   if content.is_published(post) else f"publiceras {when(published)}")
    await panel.log(what)
    return panel.go("/admin/blogg", f"{what}.")


@router.post("/blogg/{post_id}/ta-bort")
async def remove_post(post_id: str, panel: Panel = Depends(get_panel)):
    post = await panel.db["posts"].find_one_and_delete({"_id": post_id})
    if post:
        await content.content_changed(panel.db)
        await panel.log(f"Texten ”{post['title']}” är borttagen")
    return panel.go("/admin/blogg", "Texten är borttagen.")


# --- Ads ---

def ad_status(ad: dict) -> tuple[str, str, str]:
    today = local(now_utc()).date().isoformat()
    if not ad["on"]:
        return "Avstängd", "", "pause"
    if ad["ends_on"] and ad["ends_on"] < today:
        return "Slut", "", "check"
    if content.is_shown(ad):
        return "Visas", "ok", "check"
    return f"Börjar {date_of(ad['starts_on'])}", "", "clock"


NEW_AD = {"_id": "", "name": "", "link_url": "", "image_url": "", "on": True, "starts_on": None, "ends_on": None}


async def show_ads(panel: Panel, ad: dict, error: str = "") -> HTMLResponse:
    """All of them, and a form for one"""
    found = await panel.db["ads"].find({}).sort("created_at", -1).to_list()
    return await panel.page("ads.html", "Annonser", status_code=400 if error else 200, ad=ad, error=error,
                            ads=[{**each, "status": ad_status(each)} for each in found])


@router.get("/annonser")
async def ads(panel: Panel = Depends(get_panel)):
    return await show_ads(panel, NEW_AD)


@router.get("/annonser/{ad_id}")
async def ad_page(ad_id: str, panel: Panel = Depends(get_panel)):
    ad = await panel.db["ads"].find_one({"_id": ad_id})
    if not ad:
        raise PanelError(404, "Annonsen finns inte", "Den kan ha tagits bort.")
    return await show_ads(panel, ad)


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
        error = "Fyll i vem som annonserar."
    elif not is_web_address(ad["link_url"]):
        error = "Länken måste börja med https://"
    elif len(data) > IMAGE_MAX_BYTES:
        error = "Bilden är för stor. Den får vara högst 2 MB."
    elif data and not image_type(data):
        error = "Bilden måste vara i formatet PNG, JPG, GIF eller WebP."
    elif not data and not ad["image_url"]:
        error = "Välj en bild."
    elif ad["starts_on"] and ad["ends_on"] and ad["ends_on"] < ad["starts_on"]:
        error = "Den sista dagen är före den första."
    if error:
        return await show_ads(panel, ad, error)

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
    await panel.log(f"Annonsen {ad['name']} är sparad")
    return panel.go("/admin/annonser", f"Annonsen {ad['name']} är sparad.")


@router.post("/annonser/{ad_id}/{state}")
async def switch_ad(ad_id: str, state: str, panel: Panel = Depends(get_panel)):
    if state == "ta-bort":
        return await remove_ad(panel, ad_id)
    on = is_on(state)
    ad = await panel.db["ads"].find_one_and_update({"_id": ad_id}, {"$set": {"on": on}})
    if not ad:
        return panel.go("/admin/annonser", "Annonsen finns inte längre.")
    await content.content_changed(panel.db)
    what = f"Annonsen {ad['name']} är {'påslagen' if on else 'avstängd'}"
    await panel.log(what)
    return panel.go("/admin/annonser", f"{what}.")


async def remove_ad(panel: Panel, ad_id: str):
    ad = await panel.db["ads"].find_one_and_delete({"_id": ad_id})
    if ad:
        await remove_image(panel.db, ad["image_url"])
        await content.content_changed(panel.db)
        await panel.log(f"Annonsen {ad['name']} är borttagen")
    return panel.go("/admin/annonser", "Annonsen är borttagen.")
