"""How the site looks in other places: the picture when somebody shares a link, and what the search engines read"""
import io
from html import escape
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from PIL import Image

import content
import groups
import shirts
from config import SITE_URL
from content import get_entries

WIDTH, HEIGHT = 1200, 630  # What Facebook, X, LinkedIn and Messages want
MARGIN = 43
PAGES = ["", "tabell", "skytteliga", "nyheter", "jamfor", "om", "kontakt", "personuppgifter"]

router = APIRouter(dependencies=[Depends(content.fresh_content)])


# --- Pictures ---

def place(rank: int) -> str:
    """"31:a" for "trettioförsta" and "33:e" for "trettiotredje" """
    return f"{rank}:{'a' if rank % 10 in (1, 2) and rank % 100 not in (11, 12) else 'e'}"


def place_among(rank: int, total: int) -> str:
    return f"{'Etta' if rank == 1 else place(rank)} av {total} lag"


def card(team: dict, lines: List[str], text: str) -> Response:
    """The shirt of a team, with a heading and a line of text"""
    import pictures  # Needs numpy, see shirts.py

    image, color = pictures.wall((WIDTH, HEIGHT), team["wall"]), team["wall_text"]
    pictures.hang(image, shirts.draw(team), left=528, top=-24, width=684)
    pictures.logo(image, MARGIN, 36, 46, color, content.default_season())
    size = min(156, 528 / max(pictures.text_width(line, 1000, -0.02) / 1000 for line in lines))
    pictures.write_lines(image, MARGIN, HEIGHT - 114 - 0.9 * size * len(lines), lines, size, color)
    pictures.write(image, (MARGIN, HEIGHT - 52), text, 37, color, width=100, weight=700)
    return as_jpeg(image)


def as_jpeg(image: Image.Image) -> Response:
    data = io.BytesIO()
    image.save(data, "JPEG", quality=86, subsampling=0, optimize=True)
    headers = {"Cache-Control": "public, max-age=3600, s-maxage=3600, stale-while-revalidate=86400"}
    return Response(data.getvalue(), media_type="image/jpeg", headers=headers)


@router.get("/api/share.jpg", include_in_schema=False)
def site_picture():
    teams = get_entries("teams", content.default_season())
    return card(teams[0], ["Vilket", "nummer har", "ditt lag?"], f"{len(teams)} herrlag i en tabell")


@router.get("/api/share/{team_id}.jpg", include_in_schema=False)
def team_picture(team_id: str):
    found = content.latest_entry(team_id)
    if found is None:
        raise HTTPException(404, "Laget finns inte")
    season, team = found
    name = team["team_name"]
    year = "" if season == content.default_season() else f" {season}"
    lines = name.rsplit(" ", 1) if len(name) > 12 else [name]
    if not team["rank"]:
        return card(team, lines, "Får sitt nummer efter första matchen")
    return card(team, lines, place_among(team["rank"], sum(bool(each["rank"]) for each in get_entries("teams", season))) + year)


@router.get("/api/share/derby/{slug}.jpg", include_in_schema=False)
def derby_picture(slug: str):
    """Half of the picture for each team"""
    import pictures  # Needs numpy, see shirts.py

    page = groups.derby_page(slug)
    if not page or "compare" in page:
        raise HTTPException(404, "Derbyt finns inte")
    image, half = Image.new("RGB", (WIDTH, HEIGHT)), WIDTH // 2
    for i, team in enumerate(page["teams"]):
        wall = pictures.wall((half, HEIGHT), team["wall"])
        pictures.hang(wall, shirts.draw(team), left=40, top=44, width=520)
        image.paste(wall, (i * half, 0))
    return as_jpeg(image)


def site_url(request: Request) -> str:
    return SITE_URL or str(request.base_url).rstrip("/")


@router.get("/blogg/{post_id}", include_in_schema=False)
def link_to_a_post(post_id: str, request: Request):
    """For Facebook, X and others who only read the top of a page to know what to show with a link. The page itself gets its
    title when it has asked for the post. Who they are is in vercel.json and in frontend/nginx.conf.template."""
    post = next((post for post in content.published_posts() if post["_id"] == post_id), None)
    if not post:
        raise HTTPException(404, "Inlägget finns inte")
    found = content.with_teams([post], content.text_of_post)
    site = site_url(request)
    picture = f"{site}/api/share{''.join(f'/{team_id}' for team_id in found['items'][0]['teams'][:1])}.jpg"
    title, about = escape(post["title"]), escape(post["excerpt"])
    return HTMLResponse(
        f'<!doctype html><html lang="sv"><meta charset="utf-8"><title>{title} | Fotbollsliv</title>'
        f'<meta name="description" content="{about}"><meta property="og:site_name" content="Fotbollsliv">'
        f'<meta property="og:type" content="article"><meta property="og:title" content="{title}">'
        f'<meta property="og:description" content="{about}"><meta property="og:image" content="{picture}">'
        f'<meta property="og:url" content="{site}/blogg/{post_id}"><meta name="twitter:card" content="summary_large_image">'
        f"<h1>{title}</h1><p>{about}</p></html>"
    )


# --- Search engines ---


@router.get("/robots.txt", include_in_schema=False)
def robots(request: Request):
    text = f"User-agent: *\nDisallow: /admin\n\nSitemap: {site_url(request)}/sitemap.xml\n"
    return Response(text, media_type="text/plain", headers={"Cache-Control": "public, max-age=3600, s-maxage=3600"})


def every_page() -> List[str]:
    """What the search engines should have, like "lag/umea-ff". The first page is ""."""
    teams = {team["team_id"]: None for season in sorted(content.shown_seasons(), reverse=True)
             for team in get_entries("teams", season)}
    posts = [post["_id"] for post in content.published_posts()]
    return [*PAGES, *(["blogg"] if posts else []), *(f"blogg/{post}" for post in posts), *(f"lag/{team}" for team in teams),
            *groups.every_page()]


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request):
    """The ids of teams and posts have only letters, digits and dashes, so nothing needs escaping"""
    addresses = [f"{site_url(request)}/{page}" for page in every_page()]
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += "".join(f"<url><loc>{address}</loc></url>\n" for address in addresses) + "</urlset>\n"
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600, s-maxage=3600"})
