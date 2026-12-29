"""Colours: how light they are, and what goes on top of them"""
from typing import Optional

INK, WHITE = "#14161a", "#ffffff"
DARK_TEXT = "#111111"
UNKNOWN = {"body": "#d5d9dd", "collar": "#c4c9ce", "cuffs": "#c4c9ce", "text": INK}  # Until somebody finds out


def channels(color: str) -> list[int]:
    return [int(color[i:i + 2], 16) for i in (1, 3, 5)]


def brightness(color: str) -> float:
    """The relative luminance in WCAG: 0 for black and 1 for white"""
    red, green, blue = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in
                        (channel / 255 for channel in channels(color))]
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    dark, light = sorted([brightness(one), brightness(other)])
    return (light + 0.05) / (dark + 0.05)


def text_on(color: str) -> str:
    """White if it can be read, and otherwise black"""
    if contrast(color, WHITE) >= 4.5:
        return WHITE
    return max(DARK_TEXT, WHITE, key=lambda text: contrast(color, text))


def strength(color: str) -> int:
    """How far it is from grey"""
    return max(channels(color)) - min(channels(color))


def wall_behind(shirt: dict) -> str:
    """The colour behind a shirt. That is the strongest colour of the team. A black or white team gets a grey wall that
    the shirt can be seen on."""
    first, second = shirt["body"], shirt.get("second") or shirt["collar"]
    wall = first if strength(first) >= strength(second) - 20 else second
    if strength(wall) <= 60:
        wall = "#24272d" if brightness(first) > 0.5 else "#dfe1e3"
    if contrast(wall, WHITE) > 2.9:  # Nearly dark enough for white letters
        while contrast(wall, WHITE) < 4.7:
            wall = "#" + "".join(f"{int(channel * 0.97 + 0.5):02x}" for channel in channels(wall))
    return wall


def outline_of(shirt: dict) -> Optional[str]:
    """The number needs an outline if it is hard to see against one of the colours in the pattern"""
    if not shirt.get("pattern"):
        return None
    ground = sorted([shirt["body"], shirt["second"]], key=lambda color: contrast(color, shirt["text"]))
    return ground[1] if contrast(ground[0], shirt["text"]) < 3 else None


def shirt_in(first: str, second: str) -> dict:
    """A shirt in two colours, when that is all we know about a team"""
    text = next((color for color in (second, WHITE, INK) if contrast(color, first) >= 3), WHITE)
    return {"body": first, "collar": second, "cuffs": second, "text": text}
