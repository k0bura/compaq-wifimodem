// Draws the status display's screens on a PC, with the same code the
// modem runs (firmware/wifimodem/screen.h), so the layout can be
// checked and changed without the display.
//
//   g++ -o screen_preview firmware/tools/screen_preview.cpp
//   ./screen_preview output-directory
//
// It writes one PGM picture for each screen, four times life size, with
// lit pixels white: the start-up screen first, then the status screens.

#include <stdio.h>
#include <string>
#include "../wifimodem/screen.h"

const int SCALE = 4;

struct Sample {
  const char *file;
  screen::Status status;
};

// word, top line, last command, call timer, network name, speed
const Sample SAMPLES[] = {
  { "ready", { "Ready", "", "", "", "HomeNetwork", 9600, 0 } },
  { "ready-command", { "Ready", "", "ATZ", "", "HomeNetwork", 9600, 0 } },
  { "no-wifi", { "No WiFi", "", "AT$SCAN", "", "", 9600, 0 } },
  { "looking", { "Looking for router", "", "AT$PASS=***", "", "HomeNetwork", 9600, 0 } },
  { "dialing", { "Dialing...", "20forbeers.com:1337", "", "", "HomeNetwork", 9600, 0 } },
  { "ringing", { "Ringing...", "20forbeers.com:1337", "", "", "HomeNetwork", 9600, 0 } },
  { "connecting", { "Connecting...", "20forbeers.com:1337", "", "", "HomeNetwork", 9600, 0 } },
  { "connected", { "Connected", "20forbeers.com:1337", "", "00:04", "HomeNetwork", 9600, 0 } },
  { "connected-long", { "Connected", "20forbeers.com:1337", "", "1:23:45", "HomeNetwork", 115200, 0 } },
  { "updating", { "Updating", "", "", "", "HomeNetwork", 9600, 0 } },
  { "long-names", { "Connected", "a-very-long-host-name.example.org:6400", "", "12:07",
                    "A network name of 32 characters!", 115200, 0 } },
  // The same address part of the way along the ticker, and coming round.
  { "long-names-moving", { "Connected", "a-very-long-host-name.example.org:6400", "", "12:11",
                           "A network name of 32 characters!", 115200, 76 } },
  { "long-names-round", { "Connected", "a-very-long-host-name.example.org:6400", "", "12:19",
                          "A network name of 32 characters!", 115200, 200 } },
  { "long-command", { "Ready", "", "ATDT a-very-long-host-name.example.org:6400", "",
                      "HomeNetwork", 9600, 0 } },
};

// What the start-up screen says under its logo. On the modem these come
// from wifimodem.ino.
const char *const BOOT_VERSION = "v0.12.2";
const char *const BOOT_OWNER = "(C) 2026 Jeff Mills";

int main(int argc, char **argv) {
  if (argc != 2) {
    fprintf(stderr, "usage: %s output-directory\n", argv[0]);
    return 1;
  }
  static uint8_t frame[screen::FRAME_BYTES];
  const int count = sizeof(SAMPLES) / sizeof(SAMPLES[0]);
  for (int n = -1; n < count; n++) {
    // First the start-up screen, then the status screens.
    const char *file = n < 0 ? "boot" : SAMPLES[n].file;
    if (n < 0) screen::renderBoot(BOOT_VERSION, BOOT_OWNER, frame);
    else screen::render(SAMPLES[n].status, frame);
    std::string path = std::string(argv[1]) + "/" + file + ".pgm";
    FILE *out = fopen(path.c_str(), "wb");
    if (!out) {
      perror(path.c_str());
      return 1;
    }
    fprintf(out, "P5\n%d %d\n255\n", screen::WIDTH * SCALE, screen::HEIGHT * SCALE);
    for (int y = 0; y < screen::HEIGHT * SCALE; y++) {
      for (int x = 0; x < screen::WIDTH * SCALE; x++) {
        int px = x / SCALE, py = y / SCALE;
        bool lit = frame[(py / 8) * screen::WIDTH + px] & (1 << (py % 8));
        fputc(lit ? 255 : 0, out);
      }
    }
    fclose(out);
    printf("%s\n", path.c_str());
  }
  return 0;
}
