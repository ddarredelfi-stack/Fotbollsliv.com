"""
Makes the fonts of the site and of the apps from Mona Sans, which is in backend/fonts:

    pip install fonttools brotli skia-pathops
    python scripts/fonts.py

The site gets two small files, one for text and one for headings, two more for letters that are rare in Swedish, and one
with lighter numbers. An app needs a file for every weight. The licence does not let a changed font keep its name, so these
have one of their own.
At the end it prints the curves of the logo, for components/Logo.tsx.
"""
import io
from pathlib import Path

from fontTools import subset
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.varLib import instancer

FRONTEND = Path(__file__).parent.parent
ORIGINAL = FRONTEND.parent / "backend" / "fonts" / "MonaSans.ttf"

# The same as in lib/style.ts
SWEDISH = ("20-7E,A0,A7,A9,AB,B0,B4,B7,BB,C0-FF,131,152-153,300-304,308-30A,2013-2014,2018-201D,2022,2026,2032-2033,"
           "20AC,2212")
OTHER_LETTERS = "100-130,132-151,154-17E,18F,192,218-21B,1E80-1E85,1E9E,1EF2-1EF9"
NUMBERS = "20,25,2B-2D,30-39,A0,2212"

HEADING = {"wdth": 75, "wght": 900}
LIGHT = {"wdth": 80, "wght": 550}
LOGO = {"wdth": 84, "wght": 900}


def characters(ranges: str) -> set:
    found = set()
    for part in ranges.split(","):
        first, _, last = part.partition("-")
        found |= set(range(int(first, 16), int(last or first, 16) + 1))
    return found


def make(ranges: str, axes: dict, name: str) -> TTFont:
    font = TTFont(ORIGINAL)
    options = subset.Options(hinting=False, notdef_outline=True, name_IDs=["*"])
    options.layout_features = ["kern", "mark", "mkmk", "ccmp", "locl"]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=characters(ranges))
    subsetter.subset(font)
    file = io.BytesIO()
    font.save(file)
    font = instancer.instantiateVariableFont(TTFont(file), axes)
    for record in list(font["name"].names):
        if record.nameID == 7 or record.nameID > 14:  # The trademark, and names of what is no longer in the file
            font["name"].removeNames(record.nameID)
    for number, text in ((1, name), (2, "Regular"), (3, name), (4, name), (6, name.replace(" ", ""))):
        font["name"].setName(text, number, 3, 1, 0x409)
    return font


def save(font: TTFont, path: Path):
    font.flavor = "woff2" if path.suffix == ".woff2" else None
    font.save(path)
    print(f"{path.stat().st_size / 1000:6.1f} kB {path.relative_to(FRONTEND)}")


def curves(font: TTFont, text: str, size: float, spacing: float = 0) -> str:
    """The letters as an SVG path, from the left end of the baseline. Every step is counted from the last one, so the path
    can be put anywhere."""
    glyphs, names, scale = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm
    path, left, here = "", 0, (0, 0)
    for letter in text:
        pen = DecomposingRecordingPen(glyphs)
        glyphs[names[ord(letter)]].draw(pen)
        for command, points in pen.value:
            if command == "closePath":
                path, here = path + "z", start
                continue
            assert command in ("moveTo", "lineTo", "qCurveTo") and points[-1]
            ends = [(round(left + x * scale), round(-y * scale)) for x, y in points]
            if command == "qCurveTo":  # Between two points beside the curve there is one on it
                ends = [point for i, end in enumerate(ends[:-2])
                        for point in (end, tuple(round((a + b) / 2) for a, b in zip(end, ends[i + 1])))] + ends[-2:]
            steps = []
            for i in range(0, len(ends), 2 if command == "qCurveTo" else 1):
                part = ends[i:i + 2] if command == "qCurveTo" else ends[i:i + 1]
                steps += [f"{x - here[0]} {y - here[1]}" for x, y in part]
                here = part[-1]
            path += {"moveTo": "m", "lineTo": "l", "qCurveTo": "q"}[command] + " ".join(steps)
            if command == "moveTo":
                start = here
        left += glyphs[names[ord(letter)]].width * scale + spacing * size
    return path.replace(" -", "-")


if __name__ == "__main__":
    for name, axes in (("text", {"wdth": 100, "wght": (400, 800)}), ("heading", HEADING)):
        for ending, ranges in (("", SWEDISH), ("-more", OTHER_LETTERS)):
            save(make(ranges, axes, f"Fotbollsliv {name}"), FRONTEND / "public" / "fonts" / f"fotbollsliv-{name}{ending}.woff2")
    for weight in (400, 500, 650, 700, 800):
        font = make(f"{SWEDISH},{OTHER_LETTERS}", {"wdth": 100, "wght": weight}, f"Fotbollsliv {weight}")
        save(font, FRONTEND / "assets" / "fonts" / f"Fotbollsliv-{weight}.ttf")
    save(make(f"{SWEDISH},{OTHER_LETTERS}", HEADING, "Fotbollsliv heading"), FRONTEND / "assets" / "fonts" / "Fotbollsliv-heading.ttf")
    save(make(NUMBERS, LIGHT, "Fotbollsliv numbers"), FRONTEND / "public" / "fonts" / "fotbollsliv-numbers.woff2")
    save(make(NUMBERS, LIGHT, "Fotbollsliv numbers"), FRONTEND / "assets" / "fonts" / "Fotbollsliv-numbers.ttf")

    heading, logo = make(SWEDISH, HEADING, "-"), make(SWEDISH, LOGO, "-")
    removeOverlaps(heading, [heading.getBestCmap()[ord(digit)] for digit in "0123456789"])
    print("\nWORD", curves(logo, "fotbollsliv", 270, -0.03))
    for digit in "0123456789":
        width = heading["hmtx"][heading.getBestCmap()[ord(digit)]][0] * 190 / heading["head"].unitsPerEm
        print(digit, round(width), curves(heading, digit, 190))
