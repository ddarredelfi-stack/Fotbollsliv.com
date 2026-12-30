"""
The pictures of the shirts, at the addresses that content.py gives them.

There are also shirts that do not belong to a team, which are files on the site, and static/shirt-layers.bin, with which
a browser can draw a shirt by itself. Make them again after a change in cloth.py with:

    python shirts.py
"""
import io
import shutil
import zlib
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image

import content
from clubs import surname
from colors import UNKNOWN, WHITE
from config import ROOT_DIR

# In pixels, which is twice the width on the screen. "large" hangs on a wall, "small" is for the locker room, and "row"
# is for a list. There is only room for the number on the last one.
SIZES = {"large": 900, "small": 220, "row": 104}

BLACK = {**dict.fromkeys(("body", "collar", "cuffs"), "#17191d"), "text": WHITE}
WHITE_ONE = {"body": WHITE, "collar": "#17191d", "cuffs": "#17191d", "text": "#17191d"}
EMPTY = {**UNKNOWN, "body": "#dcdfe2", "collar": "#cfd3d7", "cuffs": "#cfd3d7"}
READY = {
    "question": (BLACK, "?", "Ditt lag"), "gone": (BLACK, "404", "Utbytt"), "own": (BLACK, "12", "Fotbollsliv"),
    "yours": (BLACK, "12", "Ditt namn"), "missing": (WHITE_ONE, "?", ""),
    "empty": (EMPTY, "", ""), "empty-row": (EMPTY, "", ""),
}

LIVE_WIDTH = 600  # The shirt that a browser draws, and the same in static/shirt.js

FOR_EVER = "public, max-age=31536000, s-maxage=31536000, immutable"

router = APIRouter(dependencies=[Depends(content.fresh_content)])


def shirt_of(entry: dict) -> dict:
    """The colours that a team or a scorer plays in"""
    return content.current.facts.get(entry["team_id"], {}).get("shirt", UNKNOWN)


def draw(entry: dict, size: str = "large") -> Image.Image:
    """The shirt of a team in the ranking, or of a player in the list of top scorers"""
    from cloth import draw_shirt  # Most servers never draw a shirt, so do not let everybody wait for numpy

    name = entry["short_name"] if "short_name" in entry else surname(entry["player_name"])
    if size == "row":
        return draw_shirt(SIZES[size], shirt_of(entry), entry["rank"] or "", number_height=0.30)
    return draw_shirt(SIZES[size], shirt_of(entry), entry["rank"] or "", name)


def find_entry(season: int, name: str) -> Optional[dict]:
    kind, name = "players" if name.startswith("scorers/") else "teams", content.id_now(name)
    return next((entry for entry in content.get_entries(kind, season)
                 if entry["shirt"].startswith(f"{season}/{name}.webp")), None)


@router.get("/api/shirts/{size}/{season}/sasongen.webp", include_in_schema=False)
def get_season_shirt(size: str, season: int):
    """For the season itself, with the year on the back. The next one is there too."""
    from cloth import draw_shirt

    if size not in SIZES or not {season, season - 1} & content.current.seasons.keys():
        raise HTTPException(404, "Tröjan finns inte")
    return as_webp(draw_shirt(SIZES[size], WHITE_ONE, f"{season % 100:02}", "Säsongen"), "public, max-age=86400, s-maxage=86400")


def as_webp(image: Image.Image, cache: str) -> Response:
    picture = io.BytesIO()
    image.save(picture, "WEBP", quality=80, alpha_quality=80)
    return Response(picture.getvalue(), media_type="image/webp", headers={"Cache-Control": cache})


@router.get("/api/shirts/{size}/{season}/{name:path}.webp", include_in_schema=False)
def get_shirt(size: str, season: int, name: str, v: str = ""):
    entry = find_entry(season, name)
    if size not in SIZES or not entry:
        raise HTTPException(404, "Tröjan finns inte")
    is_current = entry["shirt"].endswith(f"?v={v}")
    return as_webp(draw(entry, size), FOR_EVER if is_current else "public, max-age=300, s-maxage=300")


def make_ready_shirts():
    from cloth import draw_shirt

    folder = ROOT_DIR.parent / "frontend" / "public" / "shirts"
    folder.mkdir(exist_ok=True)
    for name, (shirt, number, text) in READY.items():
        size = SIZES["row" if name.endswith("-row") else "large"]
        draw_shirt(size, shirt, number, text).save(folder / f"{name}.webp", quality=80, alpha_quality=80)
    shutil.copy(ROOT_DIR / "shirt" / "shadow.webp", folder)


def layers() -> bytes:
    """What cloth.py knows about each pixel, for static/shirt.js. Every value is saved as the difference from what the
    pixels around it say, since that takes less room."""
    import numpy as np

    from cloth import cloth

    shirt = cloth(LIVE_WIDTH)
    width, height = shirt.size

    def plane(values) -> np.ndarray:
        whole = np.zeros(width * height, np.int32)
        whole[shirt.where] = np.round(values)
        return whole.reshape(height, width)

    def around(values: np.ndarray) -> tuple:
        """The pixels to the left, above and in the corner between them"""
        padded = np.pad(values, ((1, 0), (1, 0)))
        return padded[1:, :-1], padded[:-1, 1:], padded[:-1, :-1]

    def packed(values: np.ndarray) -> np.ndarray:
        left, above, corner = around(values)
        guess = left + above - corner
        to_left, to_above, to_corner = (np.abs(guess - each) for each in (left, above, corner))
        best = np.where((to_left <= to_above) & (to_left <= to_corner), left, np.where(to_above <= to_corner, above, corner))
        return values - best

    def packed_place(values: np.ndarray) -> list:
        left, above, corner = around(values)
        difference = (values - left - above + corner) & 8191
        return [difference >> 8, difference]

    can_print = np.zeros(len(shirt.where))
    can_print[shirt.for_print] = 255
    planes = [
        packed(plane(shirt.alpha)), packed(plane((np.sqrt(shirt.light) - 0.4) * 255)),
        packed(plane((np.sqrt(shirt.shine) - 0.3) / 1.45 * 255)),
        *packed_place(plane((shirt.x + 0.37) / 0.74 * 8191)), *packed_place(plane((shirt.y + 0.12) / 0.72 * 8191)),
        plane(shirt.collar * 15) * 16 + plane(shirt.cuffs * 15), plane(can_print),
    ]
    return b"".join((values & 255).astype(np.uint8).tobytes() for values in planes)


if __name__ == "__main__":
    make_ready_shirts()
    (ROOT_DIR / "static" / "shirt-layers.bin").write_bytes(zlib.compress(layers(), 9))
