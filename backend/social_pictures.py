"""
Draws the pictures for Instagram and X that social.py describes. Everything is measured in hundredths of the width, so that
a template looks the same in every size.
"""
import io
from typing import List

from PIL import Image, ImageFilter

import pictures
from cloth import HEIGHT, WIDTH, draw_shirt
from colors import INK, WHITE
from social import SIZES

BANDS = {"instagram": 11, "story": 31, "x": 6.4}  # The black one at the bottom. The app covers most of it in a story.
TALL = HEIGHT / WIDTH  # A shirt that is 1 wide

# One shirt on a wall: the size of the heading and the top of it, the top of the shirt and the width of it
ONE_SHIRT = {
    "instagram": {"raketen": (53, 7, 50, 88), "skyttekungen": (31, 5.5, 43, 90)},
    "story": {"raketen": (53, 28, 72, 98), "skyttekungen": (31, 27, 68, 100)},
    "x": {"raketen": (27, 4.5, 2.2, 50), "skyttekungen": (17, 4, 2.2, 50)},
}
ORDINARY = {"instagram": (19, 5.5, 41, 100), "story": (19, 27, 64, 106), "x": (11.8, 4, 2.2, 50)}
LETTERS = {"raketen": (-0.012, 0.76), "skyttekungen": (-0.035, 0.8)}  # The space between the letters and between the lines


class Sheet:

    def __init__(self, size: str):
        width, height = SIZES[size]
        self.image = Image.new("RGB", (width, height), INK)
        self.format = "instagram" if size == "small" else size
        self.unit = width / 100
        self.bottom = height / self.unit - BANDS[self.format]  # Of what is above the band
        self.is_wide = self.format == "x"
        self.margin = 3.2 if self.is_wide else 5

    def pixels(self, *sides: float) -> List[int]:
        return [round(side * self.unit) for side in sides]

    def hang(self, shirt: dict, left: float, top: float, right: float, bottom: float, at: tuple[float, float], width: float):
        """A wall in the colour of a team, with its shirt. The part of the shirt that is outside of the wall is not seen."""
        x, y, end, low = self.pixels(left, top, right, bottom)
        wall = pictures.wall((end - x, low - y), shirt["wall"])
        pictures.hang(wall, draw(shirt), at[0] * self.unit, at[1] * self.unit, width * self.unit)
        self.image.paste(wall, (x, y))

    def put(self, shirt: dict, left: float, top: float, width: float):
        """A shirt with a small shadow of its own, when there are more of them on the same wall"""
        x, y, wide, high, room = self.pixels(left, top, width, width * TALL, 7)
        picture = draw(shirt).resize((wide, high), Image.Resampling.LANCZOS)
        shadow = Image.new("L", (wide + 2 * room, high + 2 * room))
        shadow.paste(picture.getchannel("A").point(lambda alpha: alpha * 0.28), (room, room))
        shadow = shadow.filter(ImageFilter.GaussianBlur(1.5 * self.unit))
        away, down = self.pixels(1.2, 2)
        self.image.paste(Image.new("RGB", shadow.size, "#14181e"), (x - room - away, y - room + down), shadow)
        self.image.paste(picture, (x, y), picture)

    def fit(self, lines: List[str], largest: float, room: float, spacing: float = -0.02) -> float:
        """The size of a heading that is as large as there is room for"""
        return min(largest, room / max(pictures.text_width(line, 1000, spacing) / 1000 for line in lines))

    def heading(self, lines: List[str], top: float, size: float, color: str, spacing: float = -0.02, height: float = 0.9):
        pictures.write_lines(
            self.image, self.margin * self.unit, top * self.unit, lines, size * self.unit, color, spacing, height)

    def plain(self, text: str, left: float, middle: float, size: float, color: str):
        """Ordinary letters"""
        pictures.write_middle(self.image, left * self.unit, middle * self.unit, text, size * self.unit, color, 0, 100, 700)

    def band(self, text: str, year: int):
        size, logo = {"instagram": (3.7, 5.2), "story": (4.2, 5.2), "x": (2.1, 2.9)}[self.format]
        middle = self.bottom + (7.7 if self.format == "story" else BANDS[self.format] / 2)
        top = (middle - 1.37 * logo / 2) * self.unit
        pictures.logo(self.image, self.margin * self.unit, top, logo * self.unit, WHITE, year)
        width = pictures.text_width(text, 1000, 0, 100, 700) / 1000
        size = min(size, (100 - 2 * self.margin - 7.5 * logo) / width)
        self.plain(text, 100 - self.margin - size * width, middle, size, WHITE)


def draw(shirt: dict) -> Image.Image:
    return draw_shirt(WIDTH, shirt["look"], shirt["number"], shirt["name"])


def one_shirt(sheet: Sheet, post: dict):
    shirt, kind = post["shirts"][0], post["kind"]
    size, top, hangs, width = ONE_SHIRT[sheet.format].get(kind, ORDINARY[sheet.format])
    left = 99 - width if sheet.is_wide else (100 - width) / 2
    sheet.hang(shirt, 0, 0, 100, sheet.bottom, (left, hangs), width)
    spacing, height = LETTERS.get(kind, (-0.02, 0.9))
    size = sheet.fit(post["lines"], size, 48 if sheet.is_wide else 90, spacing)
    sheet.heading(post["lines"], top, size, shirt["text"], spacing, height)
    if small := post.get("small"):
        top += len(post["lines"]) * height * size + (2 if sheet.is_wide else 3)
        size = sheet.fit([small], *((4.2, 48) if sheet.is_wide else (6.4, 90)), -0.01)
        sheet.heading([small], top, size, shirt["text"], -0.01, 1.05)
    if sheet.is_wide:
        for i, line in enumerate(reversed(post.get("under", []))):
            sheet.plain(line, sheet.margin, sheet.bottom - 3.2 - (i + 0.5) * 1.22 * 3.5, 3.5, shirt["text"])


def two_shirts(sheet: Sheet, post: dict):
    """The team that has passed the other one hangs higher"""
    (first, second), lines = post["shirts"], post["lines"]
    top, start, side, width, higher, lower = {
        "instagram": (5.5, 47, 0, 58, 3, 17), "story": (27, 70, 0, 60, 5, 20), "x": (4, 0, 38, 34, 2.5, 11),
    }[sheet.format]
    half = (100 - side) / 2
    for shirt, left, hangs in ((first, side, higher), (second, side + half, lower)):
        sheet.hang(shirt, left, start, left + half, sheet.bottom, ((half - width) / 2, hangs), width)
    size = sheet.fit(lines, *((9, 33) if sheet.is_wide else (14, 90)))
    for i, line in enumerate(lines):
        sheet.heading([line], top + i * 0.9 * size, size, "#b4bac2" if i == 1 else WHITE)


def five_shirts(sheet: Sheet, post: dict):
    top, start, side, name, size, shirt_left, shirt_top, width = {
        "instagram": (5.5, 24, 0, 34, 8.8, 2.5, -4.2, 30), "story": (27, 48, 0, 34, 8.8, 2.5, -4.2, 30),
        "x": (4, 0, 38, 18, 4.9, 1, -2.2, 16),
    }[sheet.format]
    lines = post["lines"][0].rsplit(" ", 1) if sheet.is_wide else post["lines"]
    sheet.heading(lines, top, sheet.fit(lines, *((9.3, 32) if sheet.is_wide else (15, 90))), WHITE)
    height, spacing = (sheet.bottom - start) / len(post["shirts"]), -0.015
    for i, shirt in enumerate(post["shirts"]):
        above = start + i * height
        sheet.hang(shirt, side, above, 100, above + height, (shirt_left, shirt_top), width)
        points = pictures.text_width(shirt["points"], 1000, spacing) / 1000 * size
        room = 100 - sheet.margin - points - 3 - side - name
        for text, left, fits in (
            (shirt["name"], side + name, sheet.fit([shirt["name"]], size, room, spacing)),
            (shirt["points"], 100 - sheet.margin - points, size),
        ):
            pictures.write_middle(sheet.image, left * sheet.unit, (above + height / 2) * sheet.unit, text,
                                  fits * sheet.unit, shirt["text"], spacing)


def many_shirts(sheet: Sheet, post: dict):
    """The best team in a county, and up to four others that are smaller"""
    best, *others = post["shirts"]
    sheet.image.paste(pictures.wall((sheet.image.width, round(sheet.bottom * sheet.unit)), best["wall"]))
    top = {"instagram": 5.5, "story": 27, "x": 4}[sheet.format]
    size = sheet.fit(post["lines"], *((9, 35) if sheet.is_wide else (19, 90)))
    sheet.heading(post["lines"], top, size, best["text"])

    # Where there is room for the shirts, and how wide they are
    left, above, right, below = {
        "instagram": (4, 41, 96, 3), "story": (4, 63, 96, 3), "x": (41, 2.5, 97.5, 2.5)}[sheet.format]
    middle = (above + sheet.bottom - below) / 2
    if not others:
        width = {"instagram": 64, "story": 72, "x": 42}[sheet.format]
        return sheet.put(best, (left + right - width) / 2, middle - width * TALL / 2, width)
    if sheet.format == "story":
        width, small = 54, 20
        start = middle - ((width + small) * TALL + 2) / 2
        sheet.put(best, 50 - width / 2, start, width)
        row = len(others) * small + (len(others) - 1) * 1.5
        for i, shirt in enumerate(others):
            sheet.put(shirt, 50 - row / 2 + i * (small + 1.5), start + width * TALL + 2, small)
        return
    width, small, smaller, share, gap = (33, 19, 11, 1.4 / 2.4, 1) if sheet.is_wide else (57, 30, 17, 1.5 / 2.5, 3)
    column = (right - left - gap) * share
    sheet.put(best, left + (column - width) / 2, middle - width * TALL / 2, width)
    columns = 2 if len(others) > 2 else 1
    small, center = smaller if columns == 2 else small, (left + column + gap + right) / 2
    rows = -(-len(others) // columns)
    for i, shirt in enumerate(others):
        row, place = divmod(i, columns)
        x = center + (place - columns / 2) * small + (place - (columns - 1) / 2) * 1.5
        y = middle + (row - rows / 2) * small * TALL + (row - (rows - 1) / 2) * 1.5
        sheet.put(shirt, x, y, small)


KINDS = {"rival": two_shirts, "topp-fem": five_shirts, "bast-i-lanet": many_shirts}


def as_jpeg(post: dict, size: str) -> bytes:
    """"post" is the picture that social.py has described"""
    sheet = Sheet(size)
    KINDS.get(post["kind"], one_shirt)(sheet, post)
    sheet.band(post["band"], post["year"])
    data = io.BytesIO()
    sheet.image.save(data, "JPEG", quality=88, subsampling=0, optimize=True)
    return data.getvalue()
