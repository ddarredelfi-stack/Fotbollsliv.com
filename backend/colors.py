"""The colours of the teams, which every scarf on the site is knitted in"""
import json
from typing import List, Optional

from config import DATA_DIR

INK, WHITE = "#14181f", "#ffffff"
UNKNOWN = ["#d9dee4", "#c3cad2"]  # A grey scarf, until somebody finds out
# The contrast that the letters need. WCAG asks for 3 when they are large, but dark letters on a strong colour need more.
LIGHT_LETTERS, DARK_LETTERS = 3, 4

# Team id -> the main colour and the colour of the stripes, with the page that says so. The panel can override them.
FOUND = {
    team_id: team["colors"] for team_id, team in json.loads((DATA_DIR / "colors.json").read_text("utf-8")).items()
}


def brightness(color: str) -> float:
    """The relative luminance in WCAG: 0 for black and 1 for white"""
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    dark, light = sorted([brightness(one), brightness(other)])
    return (light + 0.05) / (dark + 0.05)


def scarf_colors(colors: Optional[List[str]]) -> List[str]:
    """The colours of the scarf, the stripes and the letters. The letters have the colour of the stripes if they can."""
    base, stripes = colors or UNKNOWN
    if contrast(base, stripes) >= (LIGHT_LETTERS if brightness(stripes) > brightness(base) else DARK_LETTERS):
        return [base, stripes, stripes]
    return [base, stripes, max(INK, WHITE, key=lambda letters: contrast(base, letters))]
