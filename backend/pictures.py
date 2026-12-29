"""Pictures to share: a shirt on a wall in the colour of the team, with large letters"""
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw

from cloth import font
from config import ROOT_DIR

# The shirt with the number of the year, in a square that is 40 wide. The site has the same one, in components/Logo.tsx.
LOGO = [(38.6, 9.8), (34, 19), (29.8, 17.2), (29.8, 37.4), (10.2, 37.4), (10.2, 17.2), (6, 19), (1.4, 9.8), (13.2, 3.4)]
NECK = (13.2, 3.4), (15.8, 5.2), (24.2, 5.2), (26.8, 3.4)  # A curve


def wall(size: Tuple[int, int], color: str) -> Image.Image:
    """Lit from above to the left, as on the site"""
    width, height = size
    x, y = np.arange(width) / width, np.arange(height)[:, None] / height
    away = np.sqrt(((x - 0.26) / 1.3) ** 2 + ((y - 0.08) / 1.05) ** 2)  # From the lamp
    light, dark = np.interp(away, [0, 0.46], [0.17, 0]), np.interp(away, [0.46, 1.05], [0, 0.17])
    pixels = np.array(Image.new("RGB", (1, 1), color)).reshape(1, 1, 3) * (1 - light - dark)[..., None] + 255 * light[..., None]
    return Image.fromarray((pixels + 0.5).astype(np.uint8))


def hang(image: Image.Image, shirt: Image.Image, left: float, top: float, width: float):
    """Put a shirt on the wall. The shadow is larger than the shirt."""
    height = width * shirt.height / shirt.width
    shadow = Image.open(ROOT_DIR / "shirt" / "shadow.webp")
    for picture, box in ((shadow, (left - 0.33 * width, top - 0.416 * height, 1.66 * width, 1.737 * height)),
                         (shirt, (left, top, width, height))):
        x, y, w, h = map(round, box)
        scaled = picture.resize((w, h), Image.Resampling.LANCZOS)
        image.paste(scaled, (x, y), scaled)


def text_width(text: str, size: float, spacing: float, width: int = 75, weight: int = 900) -> float:
    return font(size, width, weight).getlength(text) + spacing * size * len(text)


def write(image: Image.Image, at: Tuple[float, float], text: str, size: float, color: str, spacing: float = 0,
          width: int = 75, weight: int = 900):
    """One line of text, from the left end of its baseline. "spacing" is between the letters, as a part of the size."""
    draw, face, (x, y) = ImageDraw.Draw(image), font(size, width, weight), at
    for i, letter in enumerate(text):
        before = face.getlength(text[:i + 1]) - face.getlength(letter)  # With the pairs of letters that are closer
        draw.text((x + before + i * spacing * size, y), letter, color, face, anchor="ls")


def write_middle(image: Image.Image, left: float, middle: float, text: str, size: float, color: str, spacing: float = 0,
                 width: int = 75, weight: int = 900):
    """One line, with as much room above it as below"""
    ascent, descent = font(size, width, weight).getmetrics()
    write(image, (left, middle + (ascent - descent) / 2), text, size, color, spacing, width, weight)


def write_lines(image: Image.Image, left: float, top: float, lines: List[str], size: float, color: str,
                spacing: float = -0.02, height: float = 0.9):
    """A heading, like on the site. "height" is from one line to the next, as a part of the size."""
    for i, line in enumerate(lines):
        write_middle(image, left, top + (i + 0.5) * height * size, line, size, color, spacing)


def logo(image: Image.Image, left: float, top: float, size: float, color: str, year: int):
    """The shirt and the name of the site. "size" is for the letters."""
    side, sharp = round(1.37 * size), 4
    scale = side * sharp / 40
    curve = [tuple(sum(n * (1 - t) ** (3 - k) * t ** k * point[axis] for k, (n, point) in enumerate(zip((1, 3, 3, 1), NECK)))
                   for axis in (0, 1)) for t in (i / 12 for i in range(13))]
    mark = Image.new("L", (side * sharp, side * sharp))
    draw = ImageDraw.Draw(mark)
    draw.polygon([(x * scale, y * scale) for x, y in [*curve, *LOGO[:-1]]], 255)
    draw.text((20 * scale, 31 * scale), f"{year % 100:02}", 0, font(19 * scale), anchor="ms")
    mark = mark.resize((side, side), Image.Resampling.LANCZOS)
    image.paste(Image.new("RGB", mark.size, color), (round(left), round(top)), mark)
    write_middle(image, left + side + 0.37 * size, top + side / 2, "fotbollsliv", size, color, -0.03, 84)
