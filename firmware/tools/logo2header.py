#!/usr/bin/env python3
"""Draw the status display's start-up logo and write it as a C header.

The logo follows the banner of the sych0net site: the name in block
letters with a half-lit shadow, a rule that fades out at both ends,
"WiFi MODEM", and the site's tagline. It fills the top 56 rows of the
128 by 64 display. The firmware adds the bottom line itself (its
version and the copyright line), so the logo does not change from one
version to the next.

  logo2header.py output.h [preview.png]

The header in the repository was made with:

  logo2header.py firmware/wifimodem/bootlogo.h

The preview is the logo alone, four times life size. To see the whole
start-up screen as the modem draws it, use screen_preview.cpp.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font2header  # noqa: E402  (for reading the X11 fonts)

WIDTH, ROWS = 128, 56
NAME = "SYCH0NET"
PRODUCT = "WiFi MODEM"
TAGLINE = "where the phosphors never fade"
PRODUCT_FONT = "/usr/share/fonts/X11/75dpi/helvB10.pcf.gz"
TAGLINE_FONT = "/usr/share/fonts/X11/misc/4x6.pcf.gz"

# The name's letters, five cells by five.
LETTERS = {
    "S": ("#####", "#....", "#####", "....#", "#####"),
    "Y": ("#...#", "#...#", "#####", "..#..", "..#.."),
    "C": ("#####", "#....", "#....", "#....", "#####"),
    "H": ("#...#", "#...#", "#####", "#...#", "#...#"),
    "0": ("#####", "#..##", "#.#.#", "##..#", "#####"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#"),
    "E": ("#####", "#....", "####.", "#....", "#####"),
    "T": ("#####", "..#..", "..#..", "..#..", "..#.."),
}
CELL_W, CELL_H = 2, 3      # pixels in one cell
LETTER_GAP = 5             # pixels between letters
SHADOW = 2                 # the shadow lies this far right and down
NAME_TOP = 2
RULE_TOP, RULE_HEIGHT = 23, 4
RULE_LEFT, RULE_RIGHT = 6, WIDTH - 7
FADE_STEP = 5              # width of each step of the fade
PRODUCT_BASELINE, PRODUCT_SPACING = 39, 2
TAGLINE_BASELINE = 50


class Picture:
    def __init__(self):
        self.rows = [[0] * WIDTH for _ in range(ROWS)]

    def set(self, x, y):
        assert 0 <= x < WIDTH and 0 <= y < ROWS, (x, y)
        self.rows[y][x] = 1

    def shade(self, x0, y0, x1, y1, level):
        """Fills a box: level 1 lights a quarter of it, 2 half, 3 three
        quarters, 4 all, in the patterns of the shaded block characters."""
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                lit = (x % 2 == 0 and y % 2 == 0, (x + y) % 2 == 0,
                       not (x % 2 == 1 and y % 2 == 1), True)[level - 1]
                if lit:
                    self.set(x, y)

    def text(self, font, x, baseline, text, spacing=0):
        """Draws text with its pen starting at x and its baseline just
        above row `baseline`, as drawText() in screen.h does."""
        for c in text:
            (advance, _), (left, top, _, _), _, image = font.glyph[ord(c)]
            for gy in range(image.size[1]):
                for gx in range(image.size[0]):
                    if image.getpixel((gx, gy)):
                        self.set(x + left + gx, baseline + top + gy)
            x += advance + spacing

    def centred(self, font, baseline, text, spacing=0):
        width = sum(font.glyph[ord(c)][0][0] for c in text) + spacing * (len(text) - 1)
        self.text(font, (WIDTH - width) // 2, baseline, text, spacing)


def draw():
    p = Picture()
    # The name: every letter's shadow first, then the letters over them.
    letter = 5 * CELL_W
    total = len(NAME) * letter + (len(NAME) - 1) * LETTER_GAP
    left = (WIDTH - total - SHADOW) // 2
    for shadow in (True, False):
        for n, c in enumerate(NAME):
            for r, row in enumerate(LETTERS[c]):
                for k, cell in enumerate(row):
                    if cell != "#":
                        continue
                    x = left + n * (letter + LETTER_GAP) + k * CELL_W
                    y = NAME_TOP + r * CELL_H
                    if shadow:
                        p.shade(x + SHADOW, y + SHADOW, x + SHADOW + CELL_W - 1, y + SHADOW + CELL_H - 1, 2)
                    else:
                        p.shade(x, y, x + CELL_W - 1, y + CELL_H - 1, 4)
    # The rule: solid in the middle, three steps of fade at each end.
    bottom = RULE_TOP + RULE_HEIGHT - 1
    p.shade(RULE_LEFT + 3 * FADE_STEP, RULE_TOP, RULE_RIGHT - 3 * FADE_STEP, bottom, 4)
    for k, level in enumerate((1, 2, 3)):
        p.shade(RULE_LEFT + k * FADE_STEP, RULE_TOP, RULE_LEFT + (k + 1) * FADE_STEP - 1, bottom, level)
        p.shade(RULE_RIGHT - (k + 1) * FADE_STEP + 1, RULE_TOP, RULE_RIGHT - k * FADE_STEP, bottom, level)
    p.centred(font2header.load(PRODUCT_FONT), PRODUCT_BASELINE, PRODUCT, PRODUCT_SPACING)
    p.centred(font2header.load(TAGLINE_FONT), TAGLINE_BASELINE, TAGLINE)
    return p


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    p = draw()
    # As the display takes it: pages of 128 bytes, each byte a column of
    # eight rows with the top row in bit 0.
    data = []
    for page in range(ROWS // 8):
        for x in range(WIDTH):
            data.append(sum(p.rows[page * 8 + bit][x] << bit for bit in range(8)))
    with open(sys.argv[1], "w") as out:
        out.write("// Generated by firmware/tools/logo2header.py. Do not edit.\n"
                  "// The status display's start-up logo: the top %d rows of the picture,\n"
                  "// stored as the display takes them (see screen.h).\n//\n"
                  "// \"%s\" is set in the Helvetica bitmap font whose licence is in\n"
                  "// oledfont.h. The tagline is set in the X11 \"misc-fixed\" 4x6 font,\n"
                  "// which is in the public domain.\n\n"
                  "#pragma once\n#include <stdint.h>\n\n" % (ROWS, PRODUCT))
        out.write("const int BOOT_LOGO_ROWS = %d;\n" % ROWS)
        out.write("const uint8_t BOOT_LOGO[%d] = {\n" % len(data))
        for i in range(0, len(data), 16):
            out.write("  " + ",".join(str(b) for b in data[i:i + 16]) + ",\n")
        out.write("};\n")
    lit = sum(map(sum, p.rows))
    print("%s: %d bytes, %d of %d pixels lit" % (sys.argv[1], len(data), lit, WIDTH * ROWS))
    if len(sys.argv) == 3:
        from PIL import Image
        scale = 4
        im = Image.new("L", (WIDTH * scale, ROWS * scale))
        for y in range(ROWS * scale):
            for x in range(WIDTH * scale):
                im.putpixel((x, y), 255 * p.rows[y // scale][x // scale])
        im.save(sys.argv[2])


if __name__ == "__main__":
    main()
