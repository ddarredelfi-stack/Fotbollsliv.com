#!/usr/bin/env python3
"""
Turns the letters of the pixel font Jersey 10 into outlines where one unit is one stitch, for the scarves in
components/Scarf.tsx. Only needed again if a letter is missing:

    pip install fonttools
    python scripts/knit_font.py Jersey10-Regular.ttf > lib/knitFont.ts
"""
import sys

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZÅÄÖÆØÉÈÜÍÁÓÚÑÇ0123456789 ,.-/&:+'()"
STITCH = 75  # Font units


def outline(glyph, glyphs) -> str:
    """An SVG path from the left end of the baseline. After "z" the pen is back where that part began."""
    pen = DecomposingRecordingPen(glyphs)
    glyph.draw(pen)
    path, start, here = "", (0, 0), None
    for command, points in pen.value:
        if command == "closePath":
            path += "z"
            continue
        x, y = (value // STITCH for value in points[0])
        y = -y
        if command == "moveTo":
            path += f"m{x - start[0]} {y - start[1]}"
            start = (x, y)
        elif y == here[1]:
            path += f"h{x - here[0]}"
        else:
            path += f"v{y - here[1]}"
        here = (x, y)
    return path.replace(" -", "-")


font = TTFont(sys.argv[1])
glyphs, names = font.getGlyphSet(), font.getBestCmap()
print("""// Made by scripts/knit_font.py from Jersey 10, copyright 2023 The Soft Type Project Authors, SIL Open Font License 1.1.
// See assets/fonts/Jersey10-LICENSE.txt. Each letter has its width in stitches and its outline.
export const LETTERS: Record<string, [number, string]> = {""")
for letter in LETTERS:
    glyph = glyphs[names[ord(letter)]]
    quote = '"' if letter == "'" else "'"
    print(f"  {quote}{letter}{quote}: [{glyph.width // STITCH}, '{outline(glyph, glyphs)}'],")
print("};")
