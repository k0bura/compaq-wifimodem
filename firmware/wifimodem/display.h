// Status display: a 128 by 64 OLED with an SSD1306 controller on I2C.
// What it shows is drawn by screen.h.
//
// The display is optional and sits on a cable, so it may be missing, or
// be unplugged and plugged back in at any time. The modem never waits
// for it: the display has its own task, and the main loop only hands
// that task the newest status.
//
// Every few seconds the task sets the display up afresh and sends the
// whole picture, so a display that was plugged in late, or lost power
// for a moment, comes back by itself. In between it sends only the part
// of the picture that changed: a tick of the call's counter is a few
// bytes, the whole picture over a thousand.
//
// The display draws its picture afresh about 90 times a second and
// cannot be asked where it has got to, so a change that takes long to
// send is seen half made. That shows when something moves, as the
// ticker on the top line does. So the bus runs at the controller's
// fastest, and rows of the picture that changed next to each other are
// sent in one transfer, a column at a time: a letter is then never
// shown with its upper half moved and its lower half not.
//
// Everything is sent that way, the whole picture too, and every
// transfer says where it goes. The controller has a second way, a page
// at a time, but after a transfer of the first kind it put pages sent
// the second way in the wrong place (firmware 0.12.1).
//
// Brightness and which way up the picture is are handed over with the
// status, because the display's setup carries them. So is whether to
// show the start-up screen in place of the status.

#pragma once
#include <Arduino.h>
#include <Wire.h>
#include "screen.h"

namespace display {

const int PIN_SDA = 21;
const int PIN_SCL = 22;
const uint32_t I2C_HZ = 400000;    // the controller's fastest
const uint8_t ADDRESSES[] = { 0x3C, 0x3D };  // marked 0x78 and 0x7A on the module
const uint8_t COLUMN_OFFSET = 0;   // 2 for an SH1106 controller (most 1.3 inch modules)
const uint32_t REFRESH_MS = 5000;  // the whole picture is sent this often
const bool BLOCK_WRITES = true;    // false for an SH1106, which takes changes only a page at a time
const int CHUNK = 256;             // picture bytes sent at a time: the top line's two pages
const int BAND_EXTRA = 12;         // bytes on the bus that starting another transfer costs
const int PAGES = screen::HEIGHT / 8;

// Brightness levels. 0 is the display turned off. The controller's
// brightness setting alone changes little, so the lower levels also
// shorten the charge each pixel gets before it is driven and lower the
// level the unlit rows are held at. BRIGHTEST is what the display was
// set to before there were levels. The two below it were chosen from
// the datasheet and other drivers, not by eye: adjust them here.
struct Level {
  uint8_t contrast;   // command 0x81
  uint8_t precharge;  // command 0xD9
  uint8_t vcomh;      // command 0xDB
};
const Level LEVELS[] = {
  { 0x00, 0x00, 0x00 },  // 0: off, not used
  { 0x0A, 0x15, 0x00 },  // 1: dim
  { 0x60, 0xF1, 0x20 },  // 2: medium
  { 0xCF, 0xF1, 0x40 },  // 3: full
};
const uint8_t BRIGHTEST = 3;

// What the display task is handed: the status to draw and how to show it.
struct Picture {
  screen::Status status;
  uint8_t brightness;  // 0 to BRIGHTEST
  uint8_t flip;        // 1 turns the picture upside down
  uint8_t boot;        // 1 shows the start-up screen, not the status
};

QueueHandle_t queue = nullptr;
const char *bootVersion = "";      // the two lines of text on the start-up screen,
const char *bootOwner = "";        // given to begin()
volatile bool present = false;     // the display answered the last time it was tried
uint8_t frame[screen::FRAME_BYTES];  // the picture to show
uint8_t sent[screen::FRAME_BYTES];   // the picture the display holds

bool sendCommands(uint8_t address, const uint8_t *commands, size_t count) {
  Wire.beginTransmission(address);
  Wire.write((uint8_t)0x00);  // what follows is commands
  Wire.write(commands, count);
  return Wire.endTransmission() == 0;
}

// Sends columns first to last of one page of the picture, and notes
// that the display now holds them. Only for a display that cannot take
// a band (BLOCK_WRITES false): never mixed with sendBand().
bool sendColumns(uint8_t address, int page, int first, int last) {
  int column = first + COLUMN_OFFSET;
  const uint8_t position[] = { (uint8_t)(0xB0 | page),
                               (uint8_t)(column & 0x0F),
                               (uint8_t)(0x10 | (column >> 4)) };
  if (!sendCommands(address, position, sizeof(position))) return false;
  const uint8_t *row = frame + page * screen::WIDTH;
  for (int x = first; x <= last; x += CHUNK) {
    int count = last - x + 1;
    if (count > CHUNK) count = CHUNK;
    Wire.beginTransmission(address);
    Wire.write((uint8_t)0x40);  // what follows is picture
    Wire.write(row + x, count);
    if (Wire.endTransmission() != 0) return false;
  }
  memcpy(sent + page * screen::WIDTH + first, row + first, last - first + 1);
  return true;
}

bool sendBand(uint8_t address, int firstPage, int lastPage, int first, int last);

// Sets the display up, sends the whole picture and only then turns the
// display on, so a display that has just been powered never shows what
// its memory happened to hold. At brightness 0 it only turns the
// display off. Returns false as soon as the display stops answering.
bool sendWhole(uint8_t address, uint8_t brightness, bool flip) {
  if (brightness == 0) {
    static const uint8_t OFF[] = { 0xAE };
    return sendCommands(address, OFF, sizeof(OFF));
  }
  const Level &level = LEVELS[brightness > BRIGHTEST ? BRIGHTEST : brightness];
  const uint8_t setup[] = {
    0xD5, 0x80,                         // clock: the controller's default
    0xA8, 0x3F,                         // 64 rows
    0xD3, 0x00,                         // no vertical shift
    0x40,                               // the picture starts at row 0
    0x8D, 0x14,                         // make the panel's voltage on the module
    0x20, (uint8_t)(BLOCK_WRITES ? 0x01 : 0x02),  // how the picture is sent: see sendBand()
    (uint8_t)(flip ? 0xA0 : 0xA1),      // left to right
    (uint8_t)(flip ? 0xC0 : 0xC8),      // top to bottom
    0xDA, 0x12,                         // the panel's row wiring, for 128 by 64
    0x81, level.contrast,               // brightness, with the two drive levels
    0xD9, level.precharge, 0xDB, level.vcomh,
    0xA4, 0xA6, 0x2E,                   // show the picture, not inverted, not scrolling
  };
  if (!sendCommands(address, setup, sizeof(setup))) return false;
  if (BLOCK_WRITES) {
    if (!sendBand(address, 0, PAGES - 1, 0, screen::WIDTH - 1)) return false;
  } else {
    for (int page = 0; page < PAGES; page++) {
      if (!sendColumns(address, page, 0, screen::WIDTH - 1)) return false;
    }
  }
  static const uint8_t ON[] = { 0xAF };
  return sendCommands(address, ON, sizeof(ON));
}

// Sends columns first to last of pages firstPage to lastPage in one
// go, a column at a time from the top page down, and notes that the
// display now holds them. It tells the display each time which pages
// and columns are coming, so nothing depends on the transfer before.
bool sendBand(uint8_t address, int firstPage, int lastPage, int first, int last) {
  const uint8_t window[] = {
    0x20, 0x01,  // down each column, then on to the next
    0x21, (uint8_t)(first + COLUMN_OFFSET), (uint8_t)(last + COLUMN_OFFSET),
    0x22, (uint8_t)firstPage, (uint8_t)lastPage,
  };
  if (!sendCommands(address, window, sizeof(window))) return false;
  int waiting = 0;  // bytes put in the transfer that is open
  for (int x = first; x <= last; x++) {
    for (int page = firstPage; page <= lastPage; page++) {
      if (waiting == 0) {
        Wire.beginTransmission(address);
        Wire.write((uint8_t)0x40);  // what follows is picture
      }
      Wire.write(frame[page * screen::WIDTH + x]);
      if (++waiting == CHUNK) {
        if (Wire.endTransmission() != 0) return false;
        waiting = 0;
      }
    }
  }
  if (waiting > 0 && Wire.endTransmission() != 0) return false;
  for (int page = firstPage; page <= lastPage; page++) {
    int at = page * screen::WIDTH + first;
    memcpy(sent + at, frame + at, last - first + 1);
  }
  return true;
}

// Finds the columns of one page that differ from what the display
// holds, first to last. Returns false if none do.
bool changedColumns(int page, int &first, int &last) {
  const uint8_t *now = frame + page * screen::WIDTH;
  const uint8_t *was = sent + page * screen::WIDTH;
  first = 0;
  last = screen::WIDTH - 1;
  while (first <= last && now[first] == was[first]) first++;
  if (first > last) return false;
  while (now[last] == was[last]) last--;
  return true;
}

// Sends what differs from the picture the display holds. Pages that
// changed and lie next to each other go together as one band, as long
// as that takes no more bytes than sending them apart: the top line's
// two pages do, the top line and the call's counter under it do not.
bool sendChanges(uint8_t address) {
  int page = 0;
  while (page < PAGES) {
    int first, last;
    if (!changedColumns(page, first, last)) {
      page++;
      continue;
    }
    if (!BLOCK_WRITES) {
      if (!sendColumns(address, page, first, last)) return false;
      page++;
      continue;
    }
    int end = page;  // the band's last page
    int nextFirst, nextLast;
    while (end + 1 < PAGES && changedColumns(end + 1, nextFirst, nextLast)) {
      int bandFirst = nextFirst < first ? nextFirst : first;
      int bandLast = nextLast > last ? nextLast : last;
      int together = (end + 2 - page) * (bandLast - bandFirst + 1);
      int apart = (end + 1 - page) * (last - first + 1) + (nextLast - nextFirst + 1) + BAND_EXTRA;
      if (together > apart) break;
      first = bandFirst;
      last = bandLast;
      end++;
    }
    if (!sendBand(address, page, end, first, last)) return false;
    page = end + 1;
  }
  return true;
}

void task(void *) {
  Wire.setBufferSize(CHUNK + 1);  // a chunk and the byte that says it is picture
  Wire.begin(PIN_SDA, PIN_SCL, I2C_HZ);
  Wire.setTimeOut(20);  // ms, if the lines are held by something else
  Picture picture = {};
  bool havePicture = false;
  bool whole = true;       // the display must be set up and sent everything
  uint32_t wholeMs = 0;    // when that was last done
  uint8_t lastAddress = 0;

  for (;;) {
    Picture next;
    if (xQueueReceive(queue, &next, pdMS_TO_TICKS(REFRESH_MS)) == pdTRUE) {
      // The setup carries the brightness and the direction, and a
      // picture sent one way up does not turn with the setting.
      if (next.brightness != picture.brightness || next.flip != picture.flip) whole = true;
      picture = next;
      havePicture = true;
    }
    if (!havePicture) continue;
    if (millis() - wholeMs >= REFRESH_MS) whole = true;

    bool shown = false;
    for (uint8_t address : ADDRESSES) {
      Wire.beginTransmission(address);
      if (Wire.endTransmission() != 0) continue;  // nothing at this address
      if (address != lastAddress) whole = true;
      lastAddress = address;
      if (picture.boot) screen::renderBoot(bootVersion, bootOwner, frame);
      else screen::render(picture.status, frame);
      if (whole) shown = sendWhole(address, picture.brightness, picture.flip != 0);
      else if (picture.brightness == 0) shown = true;  // off: nothing to send
      else shown = sendChanges(address);
      break;
    }
    if (shown && whole) {
      whole = false;
      wholeMs = millis();
    }
    if (!shown) whole = true;  // whatever comes back needs everything
    if (shown != present) Serial.println(shown ? "display found" : "display lost");
    present = shown;
  }
}

// version and owner are what the start-up screen says under its logo.
// They must stay valid: the task keeps the pointers.
void begin(const char *version, const char *owner) {
  bootVersion = version;
  bootOwner = owner;
  queue = xQueueCreate(1, sizeof(Picture));
  xTaskCreatePinnedToCore(task, "display", 4096, nullptr, 1, nullptr, 1);
}

// Hands the display a new picture. Returns at once; only the newest
// one is kept.
void show(const Picture &picture) {
  xQueueOverwrite(queue, &picture);
}

}  // namespace display
