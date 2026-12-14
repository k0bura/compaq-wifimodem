// What the status display shows, drawn into a 128 by 64 picture.
//
// The layout follows the WiModem232 Pro's display: one large word in
// the middle for what the modem is doing, the WiFi network's name at
// the bottom left and the serial speed at the bottom right. While a
// call is being dialled or is connected, a small line at the top says
// where it goes, and once it is connected its length counts up above
// the word. An address too long for the line moves along it like a
// ticker. Between calls the top left shows the last command typed.
//
// When the modem starts it shows a start-up screen first: a logo
// (bootlogo.h), the firmware's version and the copyright line.
//
// Nothing here touches the hardware, so the same code builds on a PC:
// firmware/tools/screen_preview.cpp draws the screens to picture files.

#pragma once
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "oledfont.h"
#include "bootlogo.h"

namespace screen {

const int WIDTH = 128;
const int HEIGHT = 64;
const int FRAME_BYTES = WIDTH * HEIGHT / 8;

// Rows. The top line stays within the first 16 rows and the word below
// them, because on two-colour panels those 16 rows are a separate
// colour with a gap after them.
const int TOP_BASELINE = 11;
const int WORD_CENTRE = 33;      // the word's capitals are centred on this row
const int TIMER_BASELINE = 25;   // the call's length, when there is one,
const int WORD_CENTRE_TIMED = 38;  // and the word moved down to make room
const int BOTTOM_BASELINE = 62;
const int MARGIN = 1;
const int CORNER_GAP = 6;        // least space between the name and the speed
const int BOOT_BASELINE = 63;    // the start-up screen's bottom line, under the logo

// The ticker: an address too long for the top line stands still for a
// moment, runs off to the left, and comes round again after a gap.
const uint32_t TICKER_HOLD_MS = 2000;  // how long its start stands still
const uint32_t TICKER_STEP_MS = 50;    // it moves once in this time...
const int TICKER_STEP_PX = 1;          // ...by this much: small steps tear least
const int TICKER_GAP = 24;             // pixels between its end and its start coming round

struct Status {
  char word[24];     // the large word in the middle
  char top[64];      // top, centred: where the call goes
  char command[48];  // top left, when there is no call: the last command
  char timer[12];    // above the word: how long the call has lasted
  char ssid[33];     // bottom left
  uint32_t baud;     // bottom right
  uint16_t scroll;   // how far a top line too long for its place has moved, in pixels
};

// The picture is stored as the display takes it: eight pages of 128
// bytes, each byte a column of eight rows with the top row in bit 0.
inline void setPixel(uint8_t *frame, int x, int y) {
  if (x < 0 || x >= WIDTH || y < 0 || y >= HEIGHT) return;
  frame[(y / 8) * WIDTH + x] |= (uint8_t)(1 << (y % 8));
}

// Characters the fonts lack are drawn as a question mark.
inline const Glyph &glyphFor(const Font &font, char c) {
  uint8_t code = (uint8_t)c;
  if (code < font.first || code > font.last) code = '?';
  return font.glyphs[code - font.first];
}

inline int textWidth(const Font &font, const char *text) {
  int width = 0;
  for (; *text; text++) width += glyphFor(font, *text).advance;
  return width;
}

// Draws text with its pen starting at x and its baseline just above
// row `baseline`.
inline void drawText(uint8_t *frame, const Font &font, int x, int baseline,
                     const char *text) {
  for (; *text; text++) {
    const Glyph &g = glyphFor(font, *text);
    const uint8_t *rows = font.bits + g.offset;
    int rowBytes = (g.width + 7) / 8;
    for (int r = 0; r < g.height; r++) {
      for (int c = 0; c < g.width; c++) {
        if (rows[r * rowBytes + c / 8] & (0x80 >> (c % 8))) {
          setPixel(frame, x + g.left + c, baseline + g.top + r);
        }
      }
    }
    x += g.advance;
  }
}

// How far the top line has moved, elapsedMs after it first appeared:
// 0 for a line that fits, and for one that does not, 0 while it stands
// still and then one step more each time until it has gone round
// once. The caller keeps the time and puts the answer in
// Status::scroll.
inline uint16_t tickerOffset(const char *top, uint32_t elapsedMs) {
  int width = textWidth(font_small, top);
  if (width <= WIDTH - 2 * MARGIN) return 0;
  int round = width + TICKER_GAP;  // pixels until the text is where it started
  uint32_t steps = (round + TICKER_STEP_PX - 1) / TICKER_STEP_PX;
  uint32_t t = elapsedMs % (TICKER_HOLD_MS + steps * TICKER_STEP_MS);
  if (t < TICKER_HOLD_MS) return 0;
  uint32_t moved = ((t - TICKER_HOLD_MS) / TICKER_STEP_MS + 1) * TICKER_STEP_PX;
  return moved >= (uint32_t)round ? 0 : (uint16_t)moved;
}

// Copies text into out, shortened with "..." if it is wider than
// maxWidth pixels.
inline void fitText(const Font &font, const char *text, int maxWidth,
                    char *out, size_t outSize) {
  snprintf(out, outSize, "%s", text);
  if (textWidth(font, out) <= maxWidth) return;
  int room = maxWidth - textWidth(font, "...");
  size_t keep = strlen(out);
  if (keep > outSize - 4) keep = outSize - 4;
  while (keep > 0) {
    out[keep] = 0;
    if (textWidth(font, out) <= room) break;
    keep--;
  }
  strcpy(out + keep, "...");
}

inline void render(const Status &st, uint8_t *frame) {
  memset(frame, 0, FRAME_BYTES);
  int usable = WIDTH - 2 * MARGIN;
  char text[sizeof(st.top) + 4];

  // The word, in the largest font it fits in.
  const Font *font = &font_large;
  if (textWidth(*font, st.word) > usable) font = &font_medium;
  if (textWidth(*font, st.word) > usable) font = &font_small;
  fitText(*font, st.word, usable, text, sizeof(text));
  int capTop = (st.timer[0] ? WORD_CENTRE_TIMED : WORD_CENTRE) - font->capHeight / 2;
  drawText(frame, *font, (WIDTH - textWidth(*font, text)) / 2,
           capTop + font->capHeight, text);

  // How long the call has lasted.
  if (st.timer[0]) {
    drawText(frame, font_small, (WIDTH - textWidth(font_small, st.timer)) / 2,
             TIMER_BASELINE, st.timer);
  }

  // Where the call goes, or the last command.
  if (st.top[0]) {
    int width = textWidth(font_small, st.top);
    if (width <= usable) {
      drawText(frame, font_small, (WIDTH - width) / 2, TOP_BASELINE, st.top);
    } else {
      // Too long: the ticker. The text is drawn where it has got to, and
      // once more behind itself, coming round.
      int x = MARGIN - st.scroll;
      drawText(frame, font_small, x, TOP_BASELINE, st.top);
      drawText(frame, font_small, x + width + TICKER_GAP, TOP_BASELINE, st.top);
    }
  } else if (st.command[0]) {
    fitText(font_small, st.command, usable, text, sizeof(text));
    drawText(frame, font_small, MARGIN, TOP_BASELINE, text);
  }

  // The speed, and the network's name in whatever room is left.
  char baud[12];
  snprintf(baud, sizeof(baud), "%lu", (unsigned long)st.baud);
  int baudWidth = textWidth(font_small, baud);
  drawText(frame, font_small, WIDTH - MARGIN - baudWidth, BOTTOM_BASELINE, baud);
  fitText(font_small, st.ssid, usable - baudWidth - CORNER_GAP, text, sizeof(text));
  drawText(frame, font_small, MARGIN, BOTTOM_BASELINE, text);
}

// The start-up screen: the logo, and under it the firmware's version
// at the left and the copyright line at the right. If the two do not
// fit side by side, the version is left out.
inline void renderBoot(const char *version, const char *owner, uint8_t *frame) {
  memset(frame, 0, FRAME_BYTES);
  memcpy(frame, BOOT_LOGO, sizeof(BOOT_LOGO));
  int ownerLeft = WIDTH - MARGIN - textWidth(font_fine, owner);
  drawText(frame, font_fine, ownerLeft, BOOT_BASELINE, owner);
  if (MARGIN + textWidth(font_fine, version) + CORNER_GAP <= ownerLeft) {
    drawText(frame, font_fine, MARGIN, BOOT_BASELINE, version);
  }
}

}  // namespace screen
