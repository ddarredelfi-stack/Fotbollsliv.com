"""
Draws a shirt in any colours, with a number and a name on the back.

The pictures in shirt/ show one blank shirt, made once in a 3D program. For each pixel they say how much light it gets
and which spot of the cloth is there. The colours, the pattern and the letters are put on the flat cloth, so they follow
every fold. static/shirt.js does the same thing in a browser: change both or neither.
"""
from functools import lru_cache
from threading import Lock

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from colors import outline_of
from config import ROOT_DIR

WIDTH, HEIGHT = 900, 946  # Pixels in the pictures

# All lengths are in metres on the cloth, across from the middle of the back and up from the waist
PIXEL = 0.000788278
NUMBER_TOP, NUMBER_HEIGHT, NUMBER_ROOM = 0.402, 0.255, 0.335
NAME_BOTTOM, NAME_TOP, NAME_HEIGHT, NAME_ROOM = 0.425, 0.515, 0.052, 0.33
PRINT_WIDTH = 0.44
CAPITALS = 0.7  # How much of the size of the font a capital letter is
STRIPES = {"stripes": 0.058, "hoops": 0.052}

_drawing = Lock()  # One at a time, since a large shirt needs 100 MB of memory while it is drawn


@lru_cache(maxsize=256)
def font(size: float, width: int = 75, weight: int = 900) -> ImageFont.FreeTypeFont:
    """Mona Sans, which can be from 75 to 125 wide and from 200 to 900 heavy"""
    face = ImageFont.truetype(ROOT_DIR / "fonts" / "MonaSans.ttf", size)
    face.set_variation_by_axes([width, weight])
    return face


@lru_cache(maxsize=1024)
def linear(color: str) -> np.ndarray:
    """The amount of red, green and blue light. Light can be added and multiplied, but the numbers in a colour cannot."""
    channels = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255
    return np.where(channels <= 0.04045, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4).astype(np.float32)


_steps = np.arange(4097) / 4096
FROM_LINEAR = (np.where(_steps <= 0.0031308, _steps * 12.92, 1.055 * _steps ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


class Cloth:
    """The blank shirt in one size. Each array has a value for every pixel that shows any of it."""

    def __init__(self, width: int):
        self.size = (width, round(width * HEIGHT / WIDTH))
        self.pixel = PIXEL * WIDTH / width
        light, across, down = (
            np.asarray(Image.open(ROOT_DIR / "shirt" / f"{name}.webp")).astype(np.float32)
            for name in ("light", "across", "down")
        )
        covered = light[..., 0] > 0

        def scaled(values: np.ndarray) -> np.ndarray:
            return np.asarray(Image.fromarray(values.astype(np.float32)).resize(self.size, Image.Resampling.BOX))

        share = scaled(covered)
        self.where = np.flatnonzero(share)

        def layer(values: np.ndarray) -> np.ndarray:
            """The average of the pixels that show the shirt"""
            return (scaled(values * covered).ravel()[self.where] / share.ravel()[self.where]).astype(np.float32)

        self.alpha = (scaled(light[..., 0]).ravel()[self.where] + 0.5).astype(np.uint8)
        self.light = layer((light[..., 1] / 255 + 0.4) ** 2)
        self.shine = layer((light[..., 2] / 255 * 1.45 + 0.3) ** 2)
        self.x = layer((across[..., 0] * 256 + across[..., 1]) / 8191 * 0.74 - 0.37)
        self.y = layer((down[..., 0] * 256 + down[..., 1]) / 8191 * 0.72 - 0.12)
        self.collar, self.cuffs = layer(across[..., 2] // 16 / 15), layer(across[..., 2] % 16 / 15)
        self.for_print = np.flatnonzero(layer(down[..., 2]) > 127)

        from_middle = np.abs(self.x)
        self.on_sleeve = from_middle - np.interp(self.y, [0.30, 0.36], [0.238, 0.200]).astype(np.float32)
        self.down_sleeve = (from_middle - 0.172) * 0.6 - (self.y - 0.47) * 0.8

    def inside(self, distance: np.ndarray) -> np.ndarray:
        """1 where the distance to an edge is positive and 0 outside, with a soft edge that is a pixel wide"""
        return np.clip(distance / (self.pixel * 1.1) + 0.5, 0, 1)

    def pattern(self, name: str, stripe: float) -> np.ndarray:
        """Where the second colour is"""
        if name == "halves":
            return self.inside(self.x)
        if name == "band":
            return self.inside(0.045 - np.abs(self.y - 0.33)) * (self.on_sleeve < 0)
        if name == "sash":
            return self.inside(0.045 - np.abs((self.y - 0.25) * 0.8 + self.x * 0.6)) * (self.on_sleeve < 0)
        along = self.x if name == "stripes" else (
            np.where(self.on_sleeve > 0, 0.40 - self.down_sleeve, self.y) + 0.75 * stripe
        )
        return self.inside(stripe / 2 - np.abs((along / stripe) % 2 - 1) * stripe)

    def printed(self, bottom: float, top: float, write) -> np.ndarray:
        """Where the letters are, when they are printed between two heights on the back. "write" draws them in white on a
        flat picture, and gets the number of pixels to a metre."""
        scale = 1 / (self.pixel * 0.72)
        flat = Image.new("L", (round(PRINT_WIDTH * scale), round((top - bottom) * scale)))
        write(ImageDraw.Draw(flat), scale)
        ink, amount = np.asarray(flat).astype(np.float32) / 255, np.zeros(len(self.where), np.float32)
        row, column = (top - self.y[self.for_print]) * scale - 0.5, (PRINT_WIDTH / 2 - self.x[self.for_print]) * scale - 0.5
        near = (row >= 0) & (column >= 0) & (row < flat.height - 1) & (column < flat.width - 1)
        row, column = row[near], column[near]
        r, c = row.astype(np.int32), column.astype(np.int32)
        dr, dc = row - r, column - c
        amount[self.for_print[near]] = (
            (ink[r, c] * (1 - dc) + ink[r, c + 1] * dc) * (1 - dr) + (ink[r + 1, c] * (1 - dc) + ink[r + 1, c + 1] * dc) * dr
        )
        return amount

    def number(self, text: str, height: float, outline: float = 0) -> np.ndarray:
        bottom, top = NUMBER_TOP - height - 0.03, NUMBER_TOP + 0.03

        def write(draw, scale):
            size = height * scale / CAPITALS
            left, upper, right, lower = font(100).getbbox(text)
            size = min(100 * height * scale / (lower - upper), 100 * NUMBER_ROOM * scale / (right - left))
            left, upper, right, lower = font(size).getbbox(text)
            at = (PRINT_WIDTH * scale - left - right) / 2, ((top - bottom) * scale - upper - lower) / 2
            draw.text(at, text, 255, font(size), stroke_width=round(outline * scale))

        return self.printed(bottom, top, write)

    def name(self, text: str, spacing: float, outline: float = 0) -> np.ndarray:
        def write(draw, scale):
            size = NAME_HEIGHT * scale / CAPITALS
            wide = sum(font(size).getlength(letter) for letter in text) + spacing * scale * (len(text) - 1)
            fit = min(1, NAME_ROOM * scale / wide)
            x, middle = (PRINT_WIDTH * scale - wide * fit) / 2, (NAME_TOP - NAME_BOTTOM) * scale / 2
            baseline = middle + NAME_HEIGHT * scale * fit / 2
            for letter in text:
                draw.text((x, baseline), letter, 255, font(size * fit), anchor="ls", stroke_width=round(outline * scale))
                x += (font(size).getlength(letter) + spacing * scale) * fit

        return self.printed(NAME_BOTTOM, NAME_TOP, write)

    def dressed(self, shirt: dict, number: str = "", name: str = "", number_height: float = NUMBER_HEIGHT) -> Image.Image:
        color = np.empty((len(self.where), 3), np.float32)
        color[:] = linear(shirt["body"])

        def paint(wanted: str, amount: np.ndarray):
            np.add(color, (linear(wanted) - color) * amount[:, None], out=color)

        if pattern := shirt.get("pattern"):
            stripe = shirt["stripe"] / 1000 if shirt.get("stripe") else STRIPES.get(pattern, 0)
            paint(shirt["second"], self.pattern(pattern, stripe))
        if shirt.get("sleeves"):
            paint(shirt["sleeves"], self.inside(self.on_sleeve))
        if shirt.get("cuffs"):
            paint(shirt["cuffs"], self.cuffs)
        paint(shirt["collar"], self.collar)
        outline = outline_of(shirt)
        if number:
            if outline:
                paint(outline, self.number(number, number_height, 0.0062))
            paint(shirt["text"], self.number(number, number_height))
        if name:
            spacing = 0.014 if outline else 0.010
            if outline:
                paint(outline, self.name(name, spacing, 0.0046))
            paint(shirt["text"], self.name(name, spacing))

        color *= self.light[:, None] * 1.02
        color += self.shine[:, None] * 0.0408
        color /= 1 + np.maximum(color - 0.8, 0) * 0.55  # As a camera: strong light turns into white little by little
        pixels = np.zeros((self.size[0] * self.size[1], 4), np.uint8)
        pixels[self.where, :3] = FROM_LINEAR[(np.minimum(color, 1) * 4096).astype(np.int32)]
        pixels[self.where, 3] = self.alpha
        return Image.fromarray(pixels.reshape(self.size[1], self.size[0], 4))


@lru_cache(maxsize=4)
def cloth(width: int) -> Cloth:
    return Cloth(width)


def draw_shirt(width: int, shirt: dict, number="", name: str = "", number_height: float = NUMBER_HEIGHT) -> Image.Image:
    """The shirt on a transparent background"""
    with _drawing:
        if width > WIDTH / 2:
            return cloth(width).dressed(shirt, str(number), name.upper(), number_height)
        # Small shirts are drawn twice as large, so that the edges become smooth
        image = cloth(width * 2).dressed(shirt, str(number), name.upper(), number_height)
        return image.resize((width, round(width * HEIGHT / WIDTH)), Image.Resampling.LANCZOS)
