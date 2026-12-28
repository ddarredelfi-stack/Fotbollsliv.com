"""How the site looks in other places: the picture when somebody shares a link, and what the search engines read"""
import io
from functools import lru_cache
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from PIL import Image, ImageDraw, ImageFont

import content
from colors import INK
from config import ROOT_DIR, SITE_URL
from content import get_entries

WIDTH, HEIGHT = 1200, 630  # What Facebook, X, LinkedIn and Messages want
MARGIN = 64
MUTED, SURFACE, EDGE = "#55606d", "#f2f4f6", "#c9d0d8"
LETTER_HEIGHT = 10  # Stitches
PAGES = ["", "tabell", "skytteliga", "nyheter", "jamfor", "blogg", "om", "kontakt"]

router = APIRouter(dependencies=[Depends(content.fresh_content)])


# --- Knitting ---

@lru_cache
def font(name: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(ROOT_DIR / "fonts" / f"{name}.ttf", size)


def letters(stitch: int) -> ImageFont.FreeTypeFont:
    """The knitted letters, where one stitch is one pixel in the font"""
    return font("Jersey10", stitch * 1400 / 75)


@lru_cache
def texture(stitch: int, size: tuple[int, int]) -> Image.Image:
    """The v-shaped stitches, to lay over the colours"""
    big = stitch * 8
    tile = Image.new("RGBA", (big, big))
    draw, half, up, down = ImageDraw.Draw(tile), big / 2, big * 0.46, big * 0.54
    draw.polygon([(0, 0), (half, up), (half, big), (0, down)], (0, 0, 0, 33))
    draw.polygon([(big, 0), (half, up), (half, big), (big, down)], (255, 255, 255, 43))
    tile = tile.resize((stitch, stitch), Image.Resampling.BOX)
    cloth = Image.new("RGBA", size)
    for x in range(0, size[0], stitch):
        for y in range(0, size[1], stitch):
            cloth.paste(tile, (x, y))
    return cloth


def split_name(name: str) -> List[str]:
    """A long name goes on two lines that are about as long"""
    words = name.split()
    if len(name) <= 14 or len(words) == 1:
        return [name]
    return min(([" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))),
               key=lambda lines: max(map(len, lines)))


def draw_scarf(image: Image.Image, top: int, height: int, colors: List[str], name: str):
    """A scarf that lies across the picture, with its fringes at the edges"""
    base, stripes, text = colors
    draw, fringe = ImageDraw.Draw(image), 58
    for i, y in enumerate(range(top, top + height, 18)):
        length, color = fringe - (i * 7 % 3) * 6, base if i % 4 < 2 else stripes
        color = EDGE if color == "#ffffff" else color
        draw.rounded_rectangle([fringe - length, y + 3, fringe, y + 14], 5, color)
        draw.rounded_rectangle([WIDTH - fringe, y + 3, WIDTH - fringe + length, y + 14], 5, color)

    draw.rectangle([fringe - 6, top, WIDTH - fringe + 5, top + height - 1], base)
    for i in range(3):
        for x in (fringe + 18 + 45 * i, WIDTH - fringe - 41 - 45 * i):
            draw.rectangle([x, top, x + 22, top + height - 1], stripes)

    lines, room = split_name(name.upper()), WIDTH - 2 * (fringe + 150)
    longest = max(letters(1).getlength(line) for line in lines)
    stitch = max(1, min(10 if len(lines) == 1 else 8, int(room / longest)))
    spacing = (LETTER_HEIGHT + 5) * stitch
    baseline = top + (height + LETTER_HEIGHT * stitch - spacing * (len(lines) - 1)) // 2
    for i, line in enumerate(lines):
        x = (WIDTH - round(letters(stitch).getlength(line))) // 2
        draw.text((x, baseline + i * spacing), line, text, letters(stitch), anchor="ls")

    cloth = texture(9, (WIDTH - 2 * fringe + 12, height))
    image.paste(cloth, (fringe - 6, top), cloth)
    if base == "#ffffff":
        draw.line([fringe - 6, top, WIDTH - fringe + 5, top], EDGE)
        draw.line([fringe - 6, top + height - 1, WIDTH - fringe + 5, top + height - 1], EDGE)


def draw_row(image: Image.Image, top: int, height: int, team: dict):
    """A team in the ranking, as on the start page"""
    (base, stripes, text), stitch, draw = team["colors"], 4, ImageDraw.Draw(image)
    draw.rectangle([0, top, WIDTH, top + height - 1], base)
    for i in range(3):
        x = WIDTH - 16 * (2 * i + 1) - 8
        draw.rectangle([x, top, x + 15, top + height - 1], stripes)
    baseline = top + (height + LETTER_HEIGHT * stitch) // 2
    for x, word, anchor in ((MARGIN, str(team["rank"]), "ls"), (MARGIN + 96, team["team_name"].upper(), "ls"),
                            (WIDTH - 124, swedish(team["weighted_points"]), "rs")):
        draw.text((x, baseline), word, text, letters(stitch), anchor=anchor)
    cloth = texture(stitch, (WIDTH, height))
    image.paste(cloth, (0, top), cloth)
    if base == "#ffffff":
        draw.line([0, top, WIDTH, top], EDGE)
        draw.line([0, top + height - 1, WIDTH, top + height - 1], EDGE)


# --- The pictures ---

def swedish(number: float) -> str:
    return f"{number:.1f}".replace(".", ",")


def place(rank: int) -> str:
    """"33:a" for "trettiotrea" and "14:e" for "fjortonde" """
    ends_with_a = rank in (10, 11, 12) or (rank % 10 and rank % 100 not in range(10, 20))
    return f"{rank}:{'a' if ends_with_a else 'e'}"


def news_of_the_year(team: dict) -> str:
    if team["last_rank"] is None:
        return "Ny i tabellen" if team["is_new"] else ""
    change = team["last_rank"] - team["rank"]
    if not change:
        return "Samma plats som i fjol"
    return f"{'Upp' if change > 0 else 'Ner'} {abs(change)} {'plats' if abs(change) == 1 else 'platser'} på ett år"


def as_png(image: Image.Image) -> Response:
    data = io.BytesIO()
    image.quantize(128, dither=Image.Dither.NONE).save(data, "PNG", optimize=True)  # A third of the size
    headers = {"Cache-Control": "public, max-age=3600, s-maxage=3600, stale-while-revalidate=86400"}
    return Response(data.getvalue(), media_type="image/png", headers=headers)


@router.get("/api/share.png", include_in_schema=False)
def site_picture():
    image = Image.new("RGB", (WIDTH, HEIGHT), "#ffffff")
    ImageDraw.Draw(image).text(
        (MARGIN - 4, 128), "Var hänger din halsduk?", INK, font("FamiljenGrotesk-700", 88), anchor="ls"
    )
    for i, team in enumerate(get_entries("teams", content.default_season())[:4]):
        draw_row(image, 190 + 102 * i, 92, team)
    return as_png(image)


@router.get("/api/share/{team_id}.png", include_in_schema=False)
def team_picture(team_id: str):
    found = content.latest_entry(team_id)
    if found is None:
        raise HTTPException(404, "Laget finns inte")
    season, team = found
    image = Image.new("RGB", (WIDTH, HEIGHT), SURFACE)
    draw, bold, medium = ImageDraw.Draw(image), "FamiljenGrotesk-700", "FamiljenGrotesk-500"
    year = "" if season == content.default_season() else f" {season}"
    draw.text((MARGIN - 4, 126), f"{place(team['rank'])} i Sverige{year}", INK, font(bold, 88), anchor="ls")
    draw.text((WIDTH - MARGIN, 126), f"av {len(get_entries('teams', season))} lag", MUTED, font(medium, 40), anchor="rs")
    draw_scarf(image, 180, 270, team["colors"], team["team_name"])
    draw.text((MARGIN, 556), news_of_the_year(team), INK, font(medium, 40), anchor="ls")
    draw.text((WIDTH - MARGIN, 556), "fotbollsliv.com", INK, font(bold, 40), anchor="rs")
    return as_png(image)


# --- Search engines ---

def site_url(request: Request) -> str:
    return SITE_URL or str(request.base_url).rstrip("/")


@router.get("/robots.txt", include_in_schema=False)
def robots(request: Request):
    text = f"User-agent: *\nDisallow: /admin\n\nSitemap: {site_url(request)}/sitemap.xml\n"
    return Response(text, media_type="text/plain", headers={"Cache-Control": "public, max-age=3600, s-maxage=3600"})


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request):
    """All pages. The ids of the teams have only letters, digits and dashes, so nothing needs escaping."""
    teams = {team["team_id"]: None for season in sorted(content.current.seasons, reverse=True)
             for team in get_entries("teams", season)}
    pages = [page for page in PAGES if page != "blogg" or any(map(content.is_published, content.current.posts))]
    addresses = [f"{site_url(request)}/{page}" for page in pages + [f"lag/{team_id}" for team_id in teams]]
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    xml += "".join(f"<url><loc>{address}</loc></url>\n" for address in addresses) + "</urlset>\n"
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600, s-maxage=3600"})
