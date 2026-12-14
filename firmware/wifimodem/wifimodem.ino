// Compaq WiFi modem firmware: Hayes command set, dial sounds, dial
// timing and a status display.
//
// The ESP32 sits on the serial side of the 16550 and behaves as a
// Hayes-style modem whose "phone line" is a TCP connection:
//
//   AT$SSID=name   AT$PASS=password   join a WiFi network (saved)
//   ATDT host:port                    dial a TCP host (port 23 if omitted)
//   ATDP host:port                    the same, with pulse-dial clicks
//   ATDL                              redial        A/  repeat last command
//   +++ (with a pause each side)      back to command mode, call kept
//   ATO  return to the call           ATH  hang up
//   ATI  status (ATI1 settings, ATI2 hardware, ATI3 call times)
//   ATE  echo   ATQ  quiet   ATV  words or numbers   ATX  result detail
//   ATM0 speaker off, ATM1 on         ATL0 to ATL3 volume
//   ATSn=v  ATSn?                     S registers (see defaultSettings)
//   AT&W save settings   ATZ reload them   AT&F factory settings
//   ATS52=0                           raw TCP instead of Telnet
//   AT$OTA=password                   allow firmware updates over WiFi
//   AT$SCAN                           list the WiFi networks in range
//   AT&Zn=host:port   ATDS=n          store a host in slot n; dial it
//   AT&Z?                             list the slots and the phone book
//   AT$HELP                           list the commands
//   AT$JOIN=n,password                join network n of the last AT$SCAN
//   AT$PORT=n   AT$REBOOT             default port; restart
//   AT$BRIGHT=n                       display brightness, 0 (off) to 3 (full)
//   AT$FLIP=1                         turn the display's picture upside down
//   AT$DIM=n                          dim the display after n idle minutes
//   AT$PB=5551212,host:port           phone book: dialling 555-1212 calls the host
//   AT$PB=5551212,                    remove the entry        AT$PB?  list
//
// Dialling takes as long as it did on a real modem: dial tone, the
// digits, ringing, then a recorded handshake, and only then CONNECT.
// The timing is the same with the speaker off (ATM0). ATS50=1 skips the
// whole sequence. Any key pressed while dialling cancels the call.
//
// An optional OLED on I2C shows what the modem is doing, the WiFi
// network and the serial speed (display.h, screen.h), after a logo for
// the first seconds. The modem runs the same without it.
//
// Pins follow the GPIO table in PLAN.md ("ESP32 side").
// Board: DOIT ESP32 DEVKIT V1 (esp32:esp32:esp32doit-devkit-v1),
// arduino-esp32 core 3.x.

#include <Arduino.h>
#include <WiFi.h>
#include <Preferences.h>
#include <ArduinoOTA.h>
#include "driver/pulse_cnt.h"
#include "esp_timer.h"
#include "esp_system.h"
#include <vector>
#include "sound.h"
#include "handshake.h"
#include "dialtypes.h"
#include "display.h"

// UART side of the 16550. The modem-control lines are active low.
const int PIN_RX = 16;       // from SOUT, through the 74LVC245A
const int PIN_TX = 17;       // to SIN
const int PIN_CTS_IN = 19;   // from RTS-, through the 74LVC245A
const int PIN_RTS_OUT = 18;  // to CTS-
const int PIN_DTR_IN = 34;   // from DTR-, through the 74LVC245A
const int PIN_DCD_OUT = 27;  // to DCD-
const int PIN_RI_OUT = 26;   // to RI-
const int PIN_BAUDOUT = 35;  // from BAUDOUT-, through the 74LVC245A
const int PIN_LED = 2;       // on-board LED: lit while WiFi is connected
// The speaker output is GPIO25 (DAC1); see sound.h. The status display
// is on GPIO21 (SDA) and GPIO22 (SCL); see display.h.

const uint32_t DEFAULT_BAUD = 9600;

// The 16550 runs from the slot's 1.8432 MHz clock. BAUDOUT- is that
// clock divided by the divisor the PC programmed, which is 16 times the
// baud rate.
const uint32_t UART_CLOCK_HZ = 1843200;
const uint32_t MEASURE_INTERVAL_US = 100000;
const int PCNT_HIGH_LIMIT = 20000;

// Full transmit power. 11 dBm lost up to half of the packets with the
// PCB antenna beside the chassis. The slot supplies 350 mA in total, so
// if ATI ever reports a brownout restart, lower this first.
const wifi_power_t WIFI_TX_POWER = WIFI_POWER_19_5dBm;
const char *const HOSTNAME = "compaq-modem";

// MAJOR.MINOR.PATCH. MINOR goes up when commands or features are added,
// PATCH for fixes. MAJOR stays 0 until the firmware runs on the final
// card; after that it goes up when a command or a saved setting changes
// in a way that breaks existing use.
#define VERSION_NUMBER "0.12.2"
const char *const FIRMWARE_VERSION = VERSION_NUMBER;
const char *const VERSION_LABEL = "v" VERSION_NUMBER;   // on the start-up screen
const char *const COPYRIGHT = "(C) 2026 Jeff Mills";    // there and in ATI
// The author's signature, as on the about page of sych0.net. ATI prints
// it above the status.
const char *const SIGNATURE =
    " __    ______ __ hack...since 1 9 8 3\r\n"
    "|  |--|      |  |--.--.--.----.---.-.\r\n"
    "|    <|  --  |  _  |  |  |   _|  _  |\r\n"
    "|:.|_.|:.__.:|:.__.|:._.:|:.| |:._.:|\r\n"
    "                     \\............. [ tHE SPaCE PiRATe ]\r\n";
const uint16_t DEFAULT_PORT = 23;
const uint32_t CONNECT_LEAD_MS = 500;  // connection opens this long before CONNECT
const size_t MAX_COMMAND_LEN = 128;

HardwareSerial &pc = Serial2;
WiFiClient tcp;
Preferences prefs;

// Baud tracking.
pcnt_unit_handle_t pcntUnit = nullptr;
int lastCount = 0;
int64_t lastMeasureUs = 0;
uint32_t measuredHz = 0;      // BAUDOUT- frequency, 0 = no clock seen
uint32_t measuredBaud = 0;    // rate that frequency corresponds to
uint32_t candidateBaud = 0;   // previous measurement, for agreement
uint32_t currentBaud = DEFAULT_BAUD;

// Settings kept in flash.
String wifiSsid;
String wifiPass;
String otaPass;
uint16_t defaultPort = DEFAULT_PORT;  // AT$PORT: used when a dial string has none
uint8_t displayBrightness = display::BRIGHTEST;  // AT$BRIGHT: 0 is off
bool displayFlip = false;            // AT$FLIP: the picture upside down
uint16_t displayDimMinutes = 0;      // AT$DIM: 0 never dims
std::vector<String> scannedNames;    // from the last AT$SCAN, for AT$JOIN
bool otaRunning = false;
bool otaUpdating = false;         // an update is being received
volatile int wifiFailReason = 0;  // why the last connection attempt ended

// Modem state.
bool dataMode = false;        // true: bytes go to the call, false: AT commands
bool online = false;          // a call exists (in data mode or escaped from it)
String callTarget;
uint32_t callStartMs = 0;
uint32_t lastCallSeconds = 0;  // length of the previous call
bool lastDtr = false;
String commandLine;
String lastCommand;           // for A/
String displayCommand;        // the last command, for the display's top left;
                              // a dial command is not kept there
String lastDial;              // for ATDL
bool lastDialPulse = false;

// Settings that AT&W saves. S registers follow Hayes where one exists:
//   S2  escape character (43 is +; above 127 turns the escape off)
//   S6  seconds of dial tone before dialling
//   S7  seconds to wait for the far end before NO ANSWER
//   S8  seconds a comma in the dial string pauses for
//   S11 length of each dialled tone, and of the gap after it, in ms
//   S12 pause needed each side of +++, in 1/50 s
//   S50 1 skips the dial sequence and connects at once
//   S51 seconds of handshake sound to play, 0 for the whole recording
//   S52 1 speaks the Telnet protocol to the far end, 0 passes bytes as is
//   S53 1 prints the call's length when it ends
// The others are stored and have no effect.
const int NUM_SREG = 64;
struct Settings {
  uint8_t version;
  uint8_t echo;      // ATE
  uint8_t quiet;     // ATQ
  uint8_t verbose;   // ATV
  uint8_t speaker;   // ATM: 0 off, anything else on until connected
  uint8_t volume;    // ATL: 0 to 3
  uint8_t xLevel;    // ATX: 0 gives a bare CONNECT
  uint8_t dtrMode;   // AT&D: 0 ignore DTR, 2 hang up when it drops
  uint8_t sreg[NUM_SREG];
};
const uint8_t SETTINGS_VERSION = 2;
Settings cfg;

Settings defaultSettings() {
  Settings d = {};
  d.version = SETTINGS_VERSION;
  d.echo = 1;
  d.verbose = 1;
  d.speaker = 1;
  d.volume = 2;
  d.xLevel = 4;
  d.dtrMode = 2;
  d.sreg[2] = 43;
  d.sreg[3] = 13;
  d.sreg[4] = 10;
  d.sreg[5] = 8;
  d.sreg[6] = 2;
  d.sreg[7] = 50;
  d.sreg[8] = 2;
  d.sreg[10] = 14;
  d.sreg[11] = 95;
  d.sreg[12] = 50;
  d.sreg[52] = 1;
  return d;
}

void loadSettings() {
  Settings saved;
  if (prefs.getBytes("cfg", &saved, sizeof(saved)) == sizeof(saved) &&
      saved.version == SETTINGS_VERSION) {
    cfg = saved;
  } else {
    cfg = defaultSettings();
  }
}

// Dialling. The TCP connection is opened by its own task while the
// main loop plays the dial sequence.
SemaphoreHandle_t connectLock;
volatile ConnectResult connectResult = CR_NONE;
volatile bool connectGo = false;      // the connect task may open the connection
volatile uint32_t connectGeneration = 0;  // changes when a call attempt is abandoned
WiFiClient pendingClient;

DialPhase dialPhase = DP_NONE;
std::vector<Step> steps;
size_t stepIndex = 0;
uint32_t phaseStartMs = 0;   // start of the current step, ring or handshake
uint32_t dialStartMs = 0;
uint32_t handshakeMs = 0;
bool ringOn = false;
int ringsDone = 0;
bool speakerOn = false;      // the DAC is running for this call attempt
String dialTarget;

// Telnet state for the current call.
enum TelnetState { TS_DATA, TS_IAC, TS_OPTION, TS_SUB, TS_SUB_IAC };
TelnetState telnetState = TS_DATA;
uint8_t telnetVerb = 0;       // WILL, WONT, DO or DONT awaiting its option
uint8_t telnetSub[8];         // start of the subnegotiation being read
size_t telnetSubLen = 0;
bool telnetRxBinary = false;  // the far end sends 8-bit data unaltered
bool lastRxWasCr = false;

// Escape (+++) detection.
int plusCount = 0;
uint32_t lastRxMs = 0;

// Status display.
const uint32_t DISPLAY_INTERVAL_MS = screen::TICKER_STEP_MS;  // a picture for each step of the ticker
const uint32_t BOOT_SCREEN_MS = 3000;  // the logo shows until the modem has been up this long
const uint8_t DIMMED_BRIGHTNESS = 1;  // what AT$DIM dims to
const uint16_t DIM_MINUTES_MAX = 999;
display::Picture shownPicture;    // what the display was last given
String tickerText;            // the top line the ticker is moving,
uint32_t tickerPictures = 0;  // and how many pictures it has been in
uint32_t lastDisplayMs = 0;
uint32_t lastActivityMs = 0;      // the last key, command or call, for AT$DIM

// How often the firmware has started and why, newest first. Kept in
// flash, so that it can still be read after the power has been off.
const int RESTARTS_KEPT = 6;
struct RestartLog {
  uint32_t count;
  uint8_t reasons[RESTARTS_KEPT];  // esp_reset_reason_t values
};
RestartLog restartLog = {};

// ---------------------------------------------------------------- baud

void setupBaudCounter() {
  pcnt_unit_config_t unitCfg = {};
  unitCfg.low_limit = -1;
  unitCfg.high_limit = PCNT_HIGH_LIMIT;
  unitCfg.flags.accum_count = 1;  // keep counting across the limit
  ESP_ERROR_CHECK(pcnt_new_unit(&unitCfg, &pcntUnit));

  pcnt_chan_config_t chanCfg = {};
  chanCfg.edge_gpio_num = PIN_BAUDOUT;
  chanCfg.level_gpio_num = -1;
  pcnt_channel_handle_t chan = nullptr;
  ESP_ERROR_CHECK(pcnt_new_channel(pcntUnit, &chanCfg, &chan));
  ESP_ERROR_CHECK(pcnt_channel_set_edge_action(
    chan, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_HOLD));

  // accum_count needs a watch point at the limit it wraps on.
  ESP_ERROR_CHECK(pcnt_unit_add_watch_point(pcntUnit, PCNT_HIGH_LIMIT));
  ESP_ERROR_CHECK(pcnt_unit_enable(pcntUnit));
  ESP_ERROR_CHECK(pcnt_unit_clear_count(pcntUnit));
  ESP_ERROR_CHECK(pcnt_unit_start(pcntUnit));
  lastMeasureUs = esp_timer_get_time();
}

// Measures BAUDOUT- every 100 ms and moves the UART to the PC's rate
// once two measurements in a row agree, so a measurement that straddles
// the PC's divisor write is ignored.
void trackBaud() {
  int64_t now = esp_timer_get_time();
  int64_t elapsed = now - lastMeasureUs;
  if (elapsed < MEASURE_INTERVAL_US) return;

  int count = 0;
  pcnt_unit_get_count(pcntUnit, &count);
  uint32_t pulses = (uint32_t)(count - lastCount);
  lastCount = count;
  lastMeasureUs = now;

  measuredHz = (uint32_t)((uint64_t)pulses * 1000000 / elapsed);
  if (measuredHz < 16) {  // below the slowest divisor: clock stopped
    measuredHz = 0;
    measuredBaud = 0;
  } else {
    uint32_t divisor = (UART_CLOCK_HZ + measuredHz / 2) / measuredHz;
    if (divisor < 1) divisor = 1;
    measuredBaud = UART_CLOCK_HZ / 16 / divisor;
  }

  bool agreed = measuredBaud != 0 && measuredBaud == candidateBaud;
  candidateBaud = measuredBaud;
  if (!agreed || measuredBaud == currentBaud) return;
  pc.flush();
  pc.updateBaudRate(measuredBaud);
  currentBaud = measuredBaud;
  Serial.printf("baud -> %lu\n", (unsigned long)currentBaud);
}

// ---------------------------------------------------------------- WiFi

// Turns the WiFi driver's reason code into something to act on.
String wifiFailText() {
  switch (wifiFailReason) {
    case 0: return "still trying";
    case 201: return "network not found: check the name, the range, and that it is 2.4 GHz";
    case 210:
    case 211: return "network found, but its security mode is not supported";
    case 212: return "network found, but the signal is too weak";
    case 2:
    case 15:
    case 202:
    case 204: return "sign-in failed: wrong password, or signal too weak";
    case 200: return "signal lost";
    default: return "reason " + String(wifiFailReason);
  }
}

void onWifiEvent(WiFiEvent_t event, WiFiEventInfo_t info) {
  if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    wifiFailReason = info.wifi_sta_disconnected.reason;
    Serial.printf("wifi disconnected, reason %d\n", wifiFailReason);
  } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
    wifiFailReason = 0;
    Serial.println("wifi connected");
  }
}

void startWifi() {
  WiFi.disconnect(true);
  wifiFailReason = 0;
  if (wifiSsid.isEmpty()) return;
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(HOSTNAME);
  WiFi.setAutoReconnect(true);
  // Where several access points share the network name, scan every
  // channel and join the strongest. The default joins the first one
  // found, which is whichever is on the lowest channel.
  WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);
  WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);
  WiFi.begin(wifiSsid.c_str(), wifiPass.c_str());
  WiFi.setTxPower(WIFI_TX_POWER);
  // Power saving lets the radio doze between beacons, which adds up to
  // a few hundred milliseconds to every keystroke's echo.
  WiFi.setSleep(false);
}

// Firmware updates over WiFi are off until a password has been set
// with AT$OTA=, so nobody else on the network can reflash the modem.
void serviceOta() {
  if (!otaRunning) {
    if (otaPass.isEmpty() || WiFi.status() != WL_CONNECTED) return;
    ArduinoOTA.setHostname(HOSTNAME);
    ArduinoOTA.setPassword(otaPass.c_str());
    ArduinoOTA.onStart([]() {
      // Drop the call, or the call attempt, and silence the speaker.
      if (dialPhase != DP_NONE) endDial("NO CARRIER");
      hangUp();
      // The main loop stops until the update is over, so say so now.
      otaUpdating = true;
      updateDisplay();
    });
    ArduinoOTA.onError([](ota_error_t) {
      otaUpdating = false;
    });
    ArduinoOTA.begin();
    otaRunning = true;
  }
  ArduinoOTA.handle();
}

// ---------------------------------------------------------------- display

// The last command line as the display may show it. A dial command is
// not among them: while its call lasts the top line says where the call
// goes, and once the call is over that address should not stay up.
//
// What follows AT$PASS= or AT$OTA=, or the comma of AT$JOIN=, is a
// password, and the display can be read from outside the case. A $
// command takes the rest of the line, so the first $ is where it starts.
String commandForDisplay() {
  String up = displayCommand;
  up.toUpperCase();
  int dollar = up.indexOf('$');
  if (dollar < 0) return displayCommand;
  String rest = up.substring(dollar + 1);
  int cut = -1;
  if (rest.startsWith("PASS=")) cut = dollar + 6;
  else if (rest.startsWith("OTA=")) cut = dollar + 5;
  else if (rest.startsWith("JOIN=")) cut = up.indexOf(',', dollar) + 1;  // 0 if no comma
  if (cut <= 0) return displayCommand;
  return displayCommand.substring(0, cut) + "***";
}

// The brightness to show at. With AT$DIM set, the display drops to its
// dimmest once nothing has been typed for that long and no call is being
// made, and comes back at the next key.
uint8_t brightnessNow() {
  if (dialPhase != DP_NONE || online || otaUpdating) lastActivityMs = millis();
  if (displayDimMinutes == 0 || displayBrightness <= DIMMED_BRIGHTNESS) return displayBrightness;
  uint32_t idleMs = millis() - lastActivityMs;
  return idleMs >= displayDimMinutes * 60000UL ? DIMMED_BRIGHTNESS : displayBrightness;
}

// Works out what the status display should say and hands it over if it
// has changed. "Ready", "Dialing..." and "Connected", the call's host
// and length, and the last command at the top left are as on the
// WiModem232 Pro; "Looking for router" is from an older WiModem232; the
// other words are this firmware's own.
void updateDisplay() {
  const char *word = "Ready";
  if (otaUpdating) word = "Updating";
  else if (dialPhase == DP_PRELUDE) word = "Dialing...";
  else if (dialPhase == DP_RING) word = "Ringing...";
  else if (dialPhase != DP_NONE) word = "Connecting...";
  else if (online) word = "Connected";
  else if (wifiSsid.isEmpty()) word = "No WiFi";
  else if (WiFi.status() != WL_CONNECTED) word = "Looking for router";

  display::Picture picture;
  memset(&picture, 0, sizeof(picture));  // every byte, so that memcmp below is exact
  screen::Status &status = picture.status;
  strlcpy(status.word, word, sizeof(status.word));
  if (dialPhase != DP_NONE) {
    strlcpy(status.top, dialTarget.c_str(), sizeof(status.top));
  } else if (online) {
    strlcpy(status.top, callTarget.c_str(), sizeof(status.top));
    // Minutes and seconds, with hours in front once there are any.
    uint32_t seconds = (millis() - callStartMs) / 1000;
    if (seconds < 3600) {
      snprintf(status.timer, sizeof(status.timer), "%02lu:%02lu",
               (unsigned long)(seconds / 60), (unsigned long)(seconds % 60));
    } else {
      strlcpy(status.timer, clockText(seconds).c_str(), sizeof(status.timer));
    }
  } else if (!otaUpdating) {
    strlcpy(status.command, commandForDisplay().c_str(), sizeof(status.command));
  }
  strlcpy(status.ssid, wifiSsid.c_str(), sizeof(status.ssid));
  status.baud = currentBaud;

  // An address too long for the top line moves along it. It starts
  // from its beginning whenever the address changes. Its clock is the
  // count of pictures, not the time, so that it moves one step with
  // each picture however late the main loop comes round.
  if (tickerText != status.top) {
    tickerText = status.top;
    tickerPictures = 0;
  }
  status.scroll = screen::tickerOffset(status.top, tickerPictures * DISPLAY_INTERVAL_MS);

  picture.brightness = brightnessNow();
  picture.flip = displayFlip ? 1 : 0;
  picture.boot = (millis() < BOOT_SCREEN_MS && !otaUpdating) ? 1 : 0;

  if (memcmp(&picture, &shownPicture, sizeof(picture)) == 0) return;
  shownPicture = picture;
  display::show(picture);
}

void serviceDisplay() {
  if (millis() - lastDisplayMs < DISPLAY_INTERVAL_MS) return;
  lastDisplayMs = millis();
  tickerPictures++;
  updateDisplay();
}

const char *resetReasonName() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power on";
    case ESP_RST_BROWNOUT: return "brownout (5V supply dipped)";
    case ESP_RST_SW: return "software restart";
    case ESP_RST_PANIC: return "crash";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    default: return "other";
  }
}

// One word for each, for the list in ATI2.
const char *resetReasonWord(uint8_t reason) {
  switch (reason) {
    case ESP_RST_POWERON: return "power";
    case ESP_RST_BROWNOUT: return "brownout";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "crash";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    default: return "other";
  }
}

// Adds this start to the restart history. A start that never gets this
// far leaves no trace, which says something too.
void noteRestart() {
  RestartLog log = {};
  if (prefs.getBytesLength("restarts") == sizeof(log)) {
    prefs.getBytes("restarts", &log, sizeof(log));
  }
  memmove(log.reasons + 1, log.reasons, sizeof(log.reasons) - 1);
  log.reasons[0] = (uint8_t)esp_reset_reason();
  log.count++;
  prefs.putBytes("restarts", &log, sizeof(log));
  restartLog = log;
}

// ---------------------------------------------------------------- modem

// Hayes numeric result codes, for ATV0.
int resultCode(const char *text) {
  if (!strcmp(text, "OK")) return 0;
  if (!strcmp(text, "CONNECT")) return 1;
  if (!strcmp(text, "RING")) return 2;
  if (!strcmp(text, "NO CARRIER")) return 3;
  if (!strcmp(text, "ERROR")) return 4;
  if (!strcmp(text, "NO DIALTONE")) return 6;
  if (!strcmp(text, "BUSY")) return 7;
  if (!strcmp(text, "NO ANSWER")) return 8;
  return 4;
}

int connectCode(uint32_t baud) {
  switch (baud) {
    case 1200: return 5;
    case 2400: return 10;
    case 4800: return 11;
    case 9600: return 12;
    case 19200: return 14;
    case 38400: return 28;
    case 57600: return 18;
    case 115200: return 87;
    default: return 1;
  }
}

void sendResult(const char *text) {
  if (cfg.quiet) return;
  if (cfg.verbose) {
    pc.printf("\r\n%s\r\n", text);
  } else {
    pc.printf("%d\r", resultCode(text));
  }
}

void enterDataMode() {
  if (!cfg.quiet) {
    if (cfg.xLevel == 0) {
      sendResult("CONNECT");
    } else if (cfg.verbose) {
      pc.printf("\r\nCONNECT %lu\r\n", (unsigned long)currentBaud);
    } else {
      pc.printf("%d\r", connectCode(currentBaud));
    }
  }
  digitalWrite(PIN_DCD_OUT, LOW);
  dataMode = true;
  plusCount = 0;
  lastRxMs = millis();
}

// Formats a number of seconds as h:mm:ss.
String clockText(uint32_t seconds) {
  char text[16];
  snprintf(text, sizeof(text), "%lu:%02lu:%02lu", (unsigned long)(seconds / 3600),
           (unsigned long)(seconds / 60 % 60), (unsigned long)(seconds % 60));
  return text;
}

void hangUp() {
  if (online) {
    lastCallSeconds = (millis() - callStartMs) / 1000;
    if (cfg.sreg[53] != 0 && !cfg.quiet && cfg.verbose) {
      pc.printf("\r\nCall time %s\r\n", clockText(lastCallSeconds).c_str());
    }
  }
  tcp.stop();
  digitalWrite(PIN_DCD_OUT, HIGH);
  online = false;
  dataMode = false;
  callTarget = "";
}

// ---------------------------------------------------------------- dialling

// Opens the TCP connection for one call attempt, in two parts. The
// name is looked up at once, so a wrong name is known early. The
// connection itself waits for connectGo, which the dial sequence sets
// just before the handshake sound ends. A BBS starts talking the moment
// it is connected, and many give the terminal only a few seconds to
// answer their "do you do ANSI?" question; connected any earlier, that
// question would go unanswered while the handshake played.
// If the attempt is abandoned at any point, the connection is dropped.
void connectTask(void *arg) {
  ConnectJob *job = (ConnectJob *)arg;
  {
    WiFiClient client;
    ConnectResult result = CR_UNREACHABLE;
    IPAddress ip;
    if (WiFi.hostByName(job->host.c_str(), ip)) {
      xSemaphoreTake(connectLock, portMAX_DELAY);
      if (job->generation == connectGeneration) connectResult = CR_RESOLVED;
      xSemaphoreGive(connectLock);
      while (!connectGo && job->generation == connectGeneration) {
        vTaskDelay(pdMS_TO_TICKS(10));
      }
      uint32_t start = millis();
      if (job->generation != connectGeneration) {
        // abandoned while waiting
      } else if (client.connect(ip, job->port, job->timeoutMs)) {
        result = CR_OK;
      } else if (millis() - start + 500 < job->timeoutMs) {
        // Turned down well before the timeout: the far end refused.
        result = CR_REFUSED;
      }
    }
    xSemaphoreTake(connectLock, portMAX_DELAY);
    if (job->generation == connectGeneration) {
      if (result == CR_OK) pendingClient = client;
      connectResult = result;
    } else {
      client.stop();
    }
    xSemaphoreGive(connectLock);
  }
  delete job;
  vTaskDelete(nullptr);
}

// Forgets the call attempt in progress, closing its connection if it
// has one or as soon as it gets one.
void abandonConnect() {
  xSemaphoreTake(connectLock, portMAX_DELAY);
  connectGeneration++;
  if (connectResult == CR_OK) pendingClient.stop();
  pendingClient = WiFiClient();
  connectResult = CR_NONE;
  xSemaphoreGive(connectLock);
}

void play(sound::Kind kind, uint16_t f1 = 0, uint16_t f2 = 0) {
  if (!speakerOn) return;
  uint16_t volume = 32 << min((int)cfg.volume, 3);  // 32, 64, 128, 256
  if (kind == sound::SAMPLE) {
    sound::send(kind, volume, 0, 0, handshake_sound, handshake_sound_len);
  } else {
    sound::send(kind, volume, f1, f2);
  }
}

void speakerOff() {
  if (speakerOn) sound::send(sound::OFF);
  speakerOn = false;
}

// ---------------------------------------------------------------- phone book

// The phone book maps telephone numbers to hosts, so a DOS dialling
// directory can hold numbers. It is kept in flash as one string of
// "number=host:port" lines. Numbers are compared by their digits only,
// so 555-1212 and 5551212 are the same entry.
const size_t PHONEBOOK_MAX = 3500;  // bytes; one flash string holds under 4000

// The digits of a telephone number, or "" if the text is not one (a
// host name or an IP address has letters or dots in it).
String phoneDigits(const String &text) {
  String digits;
  for (size_t i = 0; i < text.length(); i++) {
    char c = text[i];
    if (isdigit(c)) digits += c;
    else if (!strchr("-() ,", c)) return "";
  }
  return digits;
}

// Returns the host for a number, or "" if the number is not listed.
String phonebookFind(const String &digits) {
  String book = "\n" + prefs.getString("pb", "");
  int at = book.indexOf("\n" + digits + "=");
  if (at < 0) return "";
  int start = at + digits.length() + 2;
  int end = book.indexOf('\n', start);
  return book.substring(start, end < 0 ? book.length() : end);
}

// Adds, replaces or (with an empty host) removes an entry.
bool phonebookSet(const String &digits, const String &host) {
  String book = prefs.getString("pb", "");
  String updated;
  int start = 0;
  while (start < (int)book.length()) {
    int end = book.indexOf('\n', start);
    if (end < 0) end = book.length();
    String line = book.substring(start, end);
    if (!line.isEmpty() && !line.startsWith(digits + "=")) updated += line + "\n";
    start = end + 1;
  }
  if (!host.isEmpty()) updated += digits + "=" + host + "\n";
  if (updated.length() > PHONEBOOK_MAX) return false;
  if (updated.isEmpty()) prefs.remove("pb");
  else prefs.putString("pb", updated);
  return true;
}

void phonebookList() {
  String book = prefs.getString("pb", "");
  if (book.isEmpty()) {
    pc.print("\r\nThe phone book is empty\r\n");
    return;
  }
  pc.print("\r\n");
  book.replace("\n", "\r\n");
  book.replace("=", "  ");
  pc.print(book);
}

// Stored numbers, as on a Hayes modem: AT&Zn=host:port stores one in
// slot n and ATDS=n dials it. Each slot is its own entry in flash.
const int STORED_SLOTS = 50;

String storedKey(int slot) {
  return "z" + String(slot);
}

// Runs the text after AT&Z: "?" lists everything, "n?" shows a slot,
// "n=host:port" sets it and "n=" clears it.
const char *runStored(const String &text) {
  if (text == "?") {
    pc.print("\r\n");
    for (int slot = 0; slot < STORED_SLOTS; slot++) {
      String host = prefs.getString(storedKey(slot).c_str(), "");
      if (!host.isEmpty()) pc.printf("%2d  %s\r\n", slot, host.c_str());
    }
    String book = prefs.getString("pb", "");
    book.replace("\n", "\r\n");
    book.replace("=", "  ");
    pc.print(book);
    return "OK";
  }
  size_t i = 0;
  while (i < text.length() && isdigit(text[i])) i++;
  if (i == 0 || i >= text.length()) return "ERROR";
  int slot = text.substring(0, i).toInt();
  if (slot >= STORED_SLOTS) return "ERROR";
  if (text[i] == '?') {
    pc.printf("\r\n%s\r\n", prefs.getString(storedKey(slot).c_str(), "").c_str());
    return "OK";
  }
  if (text[i] != '=') return "ERROR";
  String host = text.substring(i + 1);
  host.trim();
  if (host.isEmpty()) prefs.remove(storedKey(slot).c_str());
  else prefs.putString(storedKey(slot).c_str(), host);
  return "OK";
}

// The telephone key for a character of the host name: letters as on a
// keypad, a dot as *, a colon as #. 0 means no key.
char keyFor(char c) {
  if (isdigit(c) || c == '*' || c == '#' || c == ',') return c;
  if (isalpha(c)) return "22233344455566677778889999"[tolower(c) - 'a'];
  if (c == '.') return '*';
  if (c == ':') return '#';
  return 0;
}

void addStep(sound::Kind kind, uint32_t ms, uint16_t f1 = 0, uint16_t f2 = 0) {
  steps.push_back({ kind, f1, f2, ms });
}

// Dial tone, then the first 11 keys of the target as tones or pulses.
void buildPrelude(const String &target, bool pulse) {
  static const uint16_t ROW[4] = { 697, 770, 852, 941 };
  static const uint16_t COL[3] = { 1209, 1336, 1477 };
  static const char KEYS[] = "123456789*0#";
  uint32_t toneMs = max((int)cfg.sreg[11], 50);

  steps.clear();
  addStep(sound::TONE, cfg.sreg[6] * 1000UL, 350, 440);
  addStep(sound::SILENCE, 100);
  int keys = 0;
  for (size_t i = 0; i < target.length() && keys < 11; i++) {
    char key = keyFor(target[i]);
    if (key == 0) continue;
    keys++;
    if (key == ',') {
      addStep(sound::SILENCE, cfg.sreg[8] * 1000UL);
    } else if (!pulse) {
      int k = strchr(KEYS, key) - KEYS;
      addStep(sound::TONE, toneMs, ROW[k / 3], COL[k % 3]);
      addStep(sound::SILENCE, toneMs);
    } else if (isdigit(key)) {
      // Ten pulses a second, 0 is ten pulses, then a gap between digits.
      int pulses = key == '0' ? 10 : key - '0';
      for (int n = 0; n < pulses; n++) {
        addStep(sound::NOISE, 12);
        addStep(sound::SILENCE, 88);
      }
      addStep(sound::SILENCE, 600);
    }
  }
  addStep(sound::SILENCE, 1000);
}

void startStep() {
  const Step &step = steps[stepIndex];
  play(step.kind, step.f1, step.f2);
  phaseStartMs = millis();
}

void startSteps(DialPhase phase) {
  dialPhase = phase;
  stepIndex = 0;
  startStep();
}

// Ends a call attempt that did not connect.
void endDial(const char *result) {
  speakerOff();
  abandonConnect();
  dialPhase = DP_NONE;
  sendResult(result);
}

// Ends a call attempt that did: hands the connection to the data pump.
void finishConnect() {
  speakerOff();
  xSemaphoreTake(connectLock, portMAX_DELAY);
  tcp = pendingClient;
  pendingClient = WiFiClient();
  connectResult = CR_NONE;
  xSemaphoreGive(connectLock);
  dialPhase = DP_NONE;
  if (!tcp.connected() && tcp.available() == 0) {
    tcp.stop();  // the far end hung up during the handshake sound
    sendResult("NO CARRIER");
    return;
  }
  tcp.setNoDelay(true);
  telnetReset();
  online = true;
  callStartMs = millis();
  callTarget = dialTarget;
  enterDataMode();
}

void startRing() {
  dialPhase = DP_RING;
  ringOn = true;
  ringsDone = 0;
  play(sound::TONE, 440, 480);
  phaseStartMs = millis();
}

void startHandshake() {
  dialPhase = DP_HANDSHAKE;
  handshakeMs = handshake_sound_len * 1000UL / handshake_sound_rate;
  if (cfg.sreg[51] != 0) handshakeMs = min(handshakeMs, cfg.sreg[51] * 1000UL);
  play(sound::SAMPLE);
  phaseStartMs = millis();
}

void dial(String target) {
  target.trim();
  bool pulse = false;
  String up = target;
  up.toUpperCase();
  if (up == "L") {
    target = lastDial;
    pulse = lastDialPulse;
  } else {
    // The first letter after D is the tone/pulse modifier, as on a
    // Hayes modem, so hosts are dialled with ATDT.
    if (up.startsWith("T") || up.startsWith("P")) {
      pulse = up[0] == 'P';
      target.remove(0, 1);
    }
    target.replace("\"", "");
    target.trim();
  }
  if (target.isEmpty()) {
    sendResult("ERROR");
    return;
  }

  // S=n or Sn dials stored slot n. A telephone number is looked up in
  // the phone book. The sounds still dial what was typed.
  String address = target;
  String digits = phoneDigits(target);
  up = target;
  up.toUpperCase();
  String slotText = up.startsWith("S=") ? up.substring(2) : up.substring(1);
  if (up.startsWith("S") && !slotText.isEmpty() && phoneDigits(slotText) == slotText) {
    address = slotText.toInt() < STORED_SLOTS
                ? prefs.getString(storedKey(slotText.toInt()).c_str(), "") : "";
    if (address.isEmpty()) {
      sendResult("ERROR");
      return;
    }
  } else if (!digits.isEmpty()) {
    String listed = phonebookFind(digits);
    if (!listed.isEmpty()) address = listed;
  }

  String host = address;
  uint16_t port = defaultPort;
  int colon = address.lastIndexOf(':');
  if (colon > 0) {
    host = address.substring(0, colon);
    long p = address.substring(colon + 1).toInt();
    if (p < 1 || p > 65535) {
      sendResult("ERROR");
      return;
    }
    port = (uint16_t)p;
  }
  lastDial = target;
  lastDialPulse = pulse;

  if (online) hangUp();
  if (WiFi.status() != WL_CONNECTED) {
    sendResult("NO DIALTONE");
    return;
  }

  // Start connecting now, so the dial sequence adds no time of its own.
  ConnectJob *job = new ConnectJob;
  job->host = host;
  job->port = port;
  job->timeoutMs = max((int)cfg.sreg[7], 1) * 1000UL;
  xSemaphoreTake(connectLock, portMAX_DELAY);
  job->generation = connectGeneration;
  connectResult = CR_PENDING;
  connectGo = cfg.sreg[50] != 0;  // at once only when the sequence is skipped
  xSemaphoreGive(connectLock);
  if (xTaskCreatePinnedToCore(connectTask, "connect", 8192, job, 1, nullptr, 1) != pdPASS) {
    delete job;
    connectResult = CR_NONE;
    sendResult("ERROR");
    return;
  }

  dialTarget = host + ":" + String(port);
  dialStartMs = millis();
  if (cfg.sreg[50] != 0) {
    dialPhase = DP_FAST;
    return;
  }
  speakerOn = cfg.speaker != 0;
  if (speakerOn) sound::send(sound::ON);
  buildPrelude(target, pulse);
  startSteps(DP_PRELUDE);
}

// Runs the call attempt. Every wait is timed here, not by the sound,
// so the sequence takes the same time with the speaker off.
void serviceDial(bool dtrDropped) {
  // Any character from the PC cancels the call, as on a Hayes modem.
  // A line feed straight after the command's carriage return does not.
  if (pc.available() > 0) {
    int c = pc.read();
    if (!(c == '\n' && millis() - dialStartMs < 500)) {
      endDial("NO CARRIER");
      return;
    }
  }
  if (dtrDropped) {
    endDial("NO CARRIER");
    return;
  }

  uint32_t elapsed = millis() - phaseStartMs;
  ConnectResult result = connectResult;

  switch (dialPhase) {
    case DP_FAST:
      if (result == CR_OK) finishConnect();
      else if (result == CR_REFUSED) endDial("BUSY");
      else if (result == CR_UNREACHABLE) endDial("NO ANSWER");
      break;

    case DP_PRELUDE:
      if (elapsed < steps[stepIndex].ms) break;
      if (++stepIndex < steps.size()) startStep();
      else startRing();
      break;

    case DP_RING:
      // Two seconds of ringing, four of silence. The far end "answers"
      // after the first ring, or later if its name is still being
      // looked up.
      if (result == CR_UNREACHABLE) {
        endDial("NO ANSWER");
      } else if (ringOn && elapsed >= 2000) {
        ringOn = false;
        ringsDone++;
        play(sound::SILENCE);
        phaseStartMs = millis();
      } else if (result == CR_RESOLVED && ringsDone >= 1) {
        startHandshake();
      } else if (!ringOn && elapsed >= 4000) {
        ringOn = true;
        play(sound::TONE, 440, 480);
        phaseStartMs = millis();
      }
      break;

    case DP_HANDSHAKE:
      // The connection is opened as the handshake sound ends, so the
      // far end's first words reach the terminal without delay. A far
      // end that refuses at this point looks like a failed handshake.
      if (elapsed + CONNECT_LEAD_MS >= handshakeMs) connectGo = true;
      if (elapsed < handshakeMs) break;
      if (result == CR_OK) finishConnect();
      else if (result == CR_REFUSED || result == CR_UNREACHABLE) endDial("NO CARRIER");
      break;

    default: break;
  }
}

// ---------------------------------------------------------------- commands

// ATI: the main status page.
void printInfo() {
  pc.print("\r\n");
  pc.print(SIGNATURE);
  pc.printf("\r\nCompaq WiFi modem, firmware %s (%s)\r\n", FIRMWARE_VERSION, __DATE__);
  pc.printf("Copyright %s\r\n", COPYRIGHT);
  if (wifiSsid.isEmpty()) {
    pc.print("WiFi: not set up (AT$SSID=name, AT$PASS=password)\r\n");
  } else if (WiFi.status() == WL_CONNECTED) {
    pc.printf("WiFi: %s, channel %d, signal %d dBm\r\n", wifiSsid.c_str(),
              (int)WiFi.channel(), (int)WiFi.RSSI());
    pc.printf("IP: %s\r\n", WiFi.localIP().toString().c_str());
  } else {
    pc.printf("WiFi: %s, not connected (%s)\r\n", wifiSsid.c_str(),
              wifiFailText().c_str());
  }
  pc.printf("MAC: %s\r\n", WiFi.macAddress().c_str());
  if (measuredHz == 0) {
    pc.printf("Serial: %lu baud (no clock seen on BAUDOUT-)\r\n",
              (unsigned long)currentBaud);
  } else {
    pc.printf("Serial: %lu baud (BAUDOUT- %lu Hz)\r\n",
              (unsigned long)currentBaud, (unsigned long)measuredHz);
  }
  pc.printf("Default port: %u, %s\r\n", defaultPort,
            cfg.sreg[52] ? "Telnet" : "raw TCP");
  if (online) {
    pc.printf("Call: connected to %s\r\n", callTarget.c_str());
  } else {
    pc.print("Call: none\r\n");
  }
  pc.printf("Speaker: %s, volume %d\r\n", cfg.speaker ? "on" : "off", cfg.volume);
  pc.printf("Updates over WiFi: %s\r\n", otaRunning ? "on" : "off");
  pc.printf("Up: %s, last restart: %s\r\n", clockText(millis() / 1000).c_str(),
            resetReasonName());
  pc.print("More: ATI1 settings, ATI2 hardware, ATI3 call times, AT$HELP\r\n");
}

// ATI2: the processor and its memory.
void printHardware() {
  pc.printf("\r\nChip: %s rev %d, %d cores, %lu MHz\r\n", ESP.getChipModel(),
            (int)ESP.getChipRevision(), (int)ESP.getChipCores(),
            (unsigned long)ESP.getCpuFreqMHz());
  pc.printf("Flash: %lu KB, firmware %lu KB of %lu KB\r\n",
            (unsigned long)(ESP.getFlashChipSize() / 1024),
            (unsigned long)(ESP.getSketchSize() / 1024),
            (unsigned long)((ESP.getSketchSize() + ESP.getFreeSketchSpace()) / 1024));
  pc.printf("Memory free: %lu KB, lowest %lu KB\r\n",
            (unsigned long)(ESP.getFreeHeap() / 1024),
            (unsigned long)(ESP.getMinFreeHeap() / 1024));
  pc.printf("Display: %s, brightness %d%s", display::present ? "connected" : "not found",
            displayBrightness, displayFlip ? ", upside down" : "");
  if (displayDimMinutes == 0) pc.print(", never dims\r\n");
  else pc.printf(", dims after %u min\r\n", displayDimMinutes);
  pc.printf("Starts: %lu, newest first:", (unsigned long)restartLog.count);
  for (int k = 0; k < RESTARTS_KEPT && (uint32_t)k < restartLog.count; k++) {
    pc.printf("%s %s", k ? "," : "", resetReasonWord(restartLog.reasons[k]));
  }
  pc.print("\r\n");
}

// ATI3: how long the modem and its calls have run.
void printCallTimes() {
  pc.printf("\r\nPowered up: %s\r\n", clockText(millis() / 1000).c_str());
  if (online) {
    pc.printf("This call: %s, to %s\r\n",
              clockText((millis() - callStartMs) / 1000).c_str(), callTarget.c_str());
  } else {
    pc.print("This call: none\r\n");
  }
  pc.printf("Last call: %s\r\n", clockText(lastCallSeconds).c_str());
}

// Kept to 21 lines, which with the command and OK fills a 25-line screen.
void printHelp() {
  pc.print("\r\n"
           "ATDT host:port   dial (ATDP pulse, ATDL redial, A/ repeat)\r\n"
           "ATDT 555-1212    dial a phone book number\r\n"
           "+++  ATO  ATH    escape, return to call, hang up\r\n"
           "ATI  ATI1 ATI2 ATI3   status, settings, hardware, call times\r\n"
           "ATM0 ATM1        speaker off, on       ATL0-3  volume\r\n"
           "ATE ATQ ATV ATX  echo, quiet, numeric results, detail\r\n"
           "AT&W ATZ AT&F    save, reload, factory settings\r\n"
           "ATS50=1          skip the dial sounds and delay\r\n"
           "ATS51=n          seconds of handshake sound (0 = all)\r\n"
           "ATS52=0          raw TCP (1 = Telnet)\r\n"
           "ATS53=1          print the call's length when it ends\r\n"
           "ATS6 S7 S8 S11   dial tone s, answer wait s, comma s, tone ms\r\n"
           "AT$SSID=name  AT$PASS=password        WiFi by name\r\n"
           "AT$SCAN  AT$JOIN=number,password      WiFi from a list\r\n"
           "AT$PORT=n        port used when none is dialled\r\n"
           "AT$BRIGHT=0-3 AT$FLIP=1 AT$DIM=min  display brightness, flip, idle dim\r\n"
           "AT$PB=number,host:port   add   AT$PB=number,  remove\r\n"
           "AT$PB?           list the phone book\r\n"
           "AT&Zn=host:port  store in slot n (0-49)   ATDS=n  dial it\r\n"
           "AT&Z?            list the slots and the phone book\r\n"
           "AT$OTA=password  allow updates over WiFi     AT$REBOOT  restart\r\n");
}

void printSettings() {
  pc.printf("\r\nE%d L%d M%d Q%d V%d X%d &D%d\r\n", cfg.echo, cfg.volume,
            cfg.speaker, cfg.quiet, cfg.verbose, cfg.xLevel, cfg.dtrMode);
  static const uint8_t SHOWN[] = { 0, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 50, 51, 52, 53 };
  for (size_t k = 0; k < sizeof(SHOWN); k++) {
    pc.printf("S%02d=%03d%s", SHOWN[k], cfg.sreg[SHOWN[k]],
              (k % 7 == 6 || k + 1 == sizeof(SHOWN)) ? "\r\n" : " ");
  }
}

// Reads the digits at position i of an upper-cased command line.
int readNumber(const String &up, size_t &i) {
  int value = 0;
  while (i < up.length() && isdigit(up[i])) {
    value = value * 10 + (up[i] - '0');
    i++;
  }
  return value;
}

// Lists the networks the modem can hear, strongest first, so a wrong
// name or a weak signal inside the case shows up at once.
void scanNetworks() {
  WiFi.disconnect(false);
  WiFi.mode(WIFI_STA);
  pc.print("\r\nScanning...\r\n");
  int found = WiFi.scanNetworks();
  if (found <= 0) {
    pc.print("No networks found\r\n");
  }
  scannedNames.clear();
  for (int k = 0; k < found && k < 20; k++) {
    scannedNames.push_back(WiFi.SSID(k));
    pc.printf("%2d  %4d dBm  ch %2d  %s  %s\r\n", k + 1, (int)WiFi.RSSI(k),
              (int)WiFi.channel(k),
              WiFi.encryptionType(k) == WIFI_AUTH_OPEN ? "open  " : "secure",
              WiFi.SSID(k).c_str());
  }
  WiFi.scanDelete();
  if (found > 0) pc.print("Join one with AT$JOIN=number,password\r\n");
  startWifi();
}

// AT$ commands take the rest of the line as their value, so SSIDs and
// passwords can contain any character.
// The number a setting was given, or -1 if it is not one.
long settingNumber(const String &text) {
  if (text.isEmpty() || text.length() > 6) return -1;
  for (size_t k = 0; k < text.length(); k++) {
    if (!isdigit((unsigned char)text[k])) return -1;
  }
  return text.toInt();
}

const char *runExtended(const String &rest) {
  String up = rest;
  up.toUpperCase();
  if (up.startsWith("SSID=")) {
    wifiSsid = rest.substring(5);
    prefs.putString("ssid", wifiSsid);
    startWifi();
    return "OK";
  }
  if (up.startsWith("PASS=")) {
    wifiPass = rest.substring(5);
    prefs.putString("pass", wifiPass);
    startWifi();
    return "OK";
  }
  if (up.startsWith("OTA=")) {
    otaPass = rest.substring(4);
    prefs.putString("ota", otaPass);
    if (otaRunning) ArduinoOTA.setPassword(otaPass.c_str());
    return "OK";
  }
  if (up.startsWith("PB=")) {
    String entry = rest.substring(3);
    int comma = entry.indexOf(',');
    if (comma < 0) return "ERROR";
    String digits = phoneDigits(entry.substring(0, comma));
    String host = entry.substring(comma + 1);
    host.trim();
    if (digits.isEmpty() || host.indexOf('=') >= 0) return "ERROR";
    return phonebookSet(digits, host) ? "OK" : "ERROR";
  }
  if (up.startsWith("JOIN=")) {
    // The number is the one AT$SCAN printed beside the network.
    String entry = rest.substring(5);
    int comma = entry.indexOf(',');
    int number = (comma < 0 ? entry : entry.substring(0, comma)).toInt();
    if (number < 1 || number > (int)scannedNames.size()) return "ERROR";
    wifiSsid = scannedNames[number - 1];
    wifiPass = comma < 0 ? "" : entry.substring(comma + 1);
    prefs.putString("ssid", wifiSsid);
    prefs.putString("pass", wifiPass);
    startWifi();
    return "OK";
  }
  if (up.startsWith("PORT=")) {
    long p = rest.substring(5).toInt();
    if (p < 1 || p > 65535) return "ERROR";
    defaultPort = (uint16_t)p;
    prefs.putUShort("port", defaultPort);
    return "OK";
  }
  if (up == "PORT?") {
    pc.printf("\r\n%u\r\n", defaultPort);
    return "OK";
  }
  // The display's settings are saved at once, like the port.
  if (up.startsWith("BRIGHT=")) {
    long n = settingNumber(up.substring(7));
    if (n < 0 || n > display::BRIGHTEST) return "ERROR";
    displayBrightness = (uint8_t)n;
    prefs.putUChar("bright", displayBrightness);
    return "OK";
  }
  if (up.startsWith("FLIP=")) {
    long n = settingNumber(up.substring(5));
    if (n < 0 || n > 1) return "ERROR";
    displayFlip = n == 1;
    prefs.putBool("flip", displayFlip);
    return "OK";
  }
  if (up.startsWith("DIM=")) {
    long n = settingNumber(up.substring(4));
    if (n < 0 || n > DIM_MINUTES_MAX) return "ERROR";
    displayDimMinutes = (uint16_t)n;
    prefs.putUShort("dim", displayDimMinutes);
    return "OK";
  }
  if (up == "BRIGHT?") {
    pc.printf("\r\n%d\r\n", displayBrightness);
    return "OK";
  }
  if (up == "FLIP?") {
    pc.printf("\r\n%d\r\n", displayFlip ? 1 : 0);
    return "OK";
  }
  if (up == "DIM?") {
    pc.printf("\r\n%u\r\n", displayDimMinutes);
    return "OK";
  }
  if (up == "REBOOT") {
    if (dialPhase == DP_NONE) hangUp();
    sendResult("OK");
    pc.flush();
    delay(100);
    ESP.restart();
  }
  if (up == "HELP" || up == "?") {
    printHelp();
    return "OK";
  }
  if (up == "PB?") {
    phonebookList();
    return "OK";
  }
  if (up == "SCAN") {
    scanNetworks();
    return "OK";
  }
  if (up == "SSID?") {
    pc.printf("\r\n%s\r\n", wifiSsid.c_str());
    return "OK";
  }
  return "ERROR";
}

void runCommandLine(String line) {
  line.trim();
  if (line.isEmpty()) return;
  String up = line;
  up.toUpperCase();
  if (!up.startsWith("AT")) {
    sendResult("ERROR");
    return;
  }
  lastCommand = line;
  displayCommand = line;

  const char *result = "OK";
  size_t i = 2;
  while (i < up.length()) {
    char c = up[i];
    if (c == ' ') {
      i++;
      continue;
    }
    if (c == '$') {
      result = runExtended(line.substring(i + 1));
      break;
    }
    if (c == 'D') {
      displayCommand = "";
      dial(line.substring(i + 1));  // reports its own result
      return;
    }
    i++;
    if (c == '&') {
      if (i >= up.length()) {
        result = "ERROR";
        break;
      }
      char sub = up[i++];
      if (sub == 'Z') {  // takes the rest of the line
        String text = line.substring(i);
        text.trim();
        result = runStored(text);
        break;
      }
      int value = readNumber(up, i);
      switch (sub) {
        case 'D': cfg.dtrMode = value; break;
        case 'F': cfg = defaultSettings(); break;
        case 'V': printSettings(); break;
        case 'W': prefs.putBytes("cfg", &cfg, sizeof(cfg)); break;
        default: break;  // other & commands are accepted and ignored
      }
      continue;
    }
    if (c == 'S') {
      int reg = readNumber(up, i);
      if (reg >= NUM_SREG) {
        result = "ERROR";
        break;
      }
      if (i < up.length() && up[i] == '=') {
        i++;
        cfg.sreg[reg] = (uint8_t)constrain(readNumber(up, i), 0, 255);
      } else if (i < up.length() && up[i] == '?') {
        i++;
        pc.printf("\r\n%03d\r\n", cfg.sreg[reg]);
      }
      continue;
    }
    if (!isalpha(c)) {
      result = "ERROR";
      break;
    }
    int value = readNumber(up, i);
    switch (c) {
      case 'A':  // nothing ever calls this modem
        sendResult("NO CARRIER");
        return;
      case 'E': cfg.echo = value != 0; break;
      case 'H': hangUp(); break;
      case 'I':
        if (value == 1) printSettings();
        else if (value == 2) printHardware();
        else if (value == 3) printCallTimes();
        else printInfo();
        break;
      case 'L': cfg.volume = constrain(value, 0, 3); break;
      case 'M': cfg.speaker = value != 0; break;
      case 'Q': cfg.quiet = value != 0; break;
      case 'V': cfg.verbose = value != 0; break;
      case 'X': cfg.xLevel = constrain(value, 0, 4); break;
      case 'Z':
        hangUp();
        loadSettings();
        break;
      case 'O':
        if (online && tcp.connected()) {
          enterDataMode();
          return;
        }
        sendResult("NO CARRIER");
        return;
      default: break;  // the rest: accepted, ignored
    }
  }
  sendResult(result);
}

void serviceCommandMode() {
  while (pc.available() > 0 && pc.availableForWrite() > 8) {
    char c = (char)pc.read();
    lastActivityMs = millis();
    if (c == '/' && commandLine.equalsIgnoreCase("A")) {
      // A/ repeats the last command line at once, with no Enter.
      if (cfg.echo) pc.write('/');
      commandLine = "";
      runCommandLine(lastCommand);
      if (dataMode || dialPhase != DP_NONE) return;
    } else if (c == '\r') {
      if (cfg.echo) pc.write('\r');
      String line = commandLine;
      commandLine = "";
      runCommandLine(line);
      if (dataMode || dialPhase != DP_NONE) return;
    } else if (c == '\b' || c == 0x7f) {
      if (commandLine.length() > 0) {
        commandLine.remove(commandLine.length() - 1);
        if (cfg.echo) pc.print("\b \b");
      }
    } else if (c >= ' ' && commandLine.length() < MAX_COMMAND_LEN) {
      commandLine += c;
      if (cfg.echo) pc.write((uint8_t)c);
    }
  }
}

// ---------------------------------------------------------------- Telnet

// Most BBSes are reached through Telnet, which mixes option commands
// into the data. Unanswered, they show up as stray characters and the
// BBS cannot tell that the terminal does ANSI colour. The modem answers
// them itself and passes only the data to the PC.
const uint8_t T_SE = 240, T_SB = 250, T_WILL = 251, T_WONT = 252,
              T_DO = 253, T_DONT = 254, T_IAC = 255;
const uint8_t TO_BINARY = 0, TO_ECHO = 1, TO_SGA = 3, TO_TTYPE = 24, TO_NAWS = 31;

void telnetReset() {
  telnetState = TS_DATA;
  telnetSubLen = 0;
  telnetRxBinary = false;
  lastRxWasCr = false;
}

void telnetSend(uint8_t verb, uint8_t option) {
  uint8_t msg[3] = { T_IAC, verb, option };
  tcp.write(msg, 3);
}

void telnetNegotiate(uint8_t verb, uint8_t option) {
  if (verb == T_DO) {
    // What the far end asks this end to do.
    if (option == TO_NAWS) {
      telnetSend(T_WILL, option);
      static const uint8_t size[] = { T_IAC, T_SB, TO_NAWS, 0, 80, 0, 24, T_IAC, T_SE };
      tcp.write(size, sizeof(size));
    } else if (option == TO_BINARY || option == TO_SGA || option == TO_TTYPE) {
      telnetSend(T_WILL, option);
    } else {
      telnetSend(T_WONT, option);
    }
  } else if (verb == T_WILL) {
    // What the far end offers to do itself.
    if (option == TO_BINARY || option == TO_ECHO || option == TO_SGA) {
      telnetSend(T_DO, option);
      if (option == TO_BINARY) telnetRxBinary = true;
    } else {
      telnetSend(T_DONT, option);
    }
  } else if (verb == T_WONT && option == TO_BINARY) {
    telnetRxBinary = false;
  }
}

void telnetSubDone() {
  // The only request answered: "send your terminal type".
  if (telnetSubLen >= 2 && telnetSub[0] == TO_TTYPE && telnetSub[1] == 1) {
    static const uint8_t reply[] = { T_IAC, T_SB, TO_TTYPE, 0,
                                     'A', 'N', 'S', 'I', T_IAC, T_SE };
    tcp.write(reply, sizeof(reply));
  }
}

// Removes Telnet commands from n received bytes, in place, answering
// them as they are found. Returns the number of data bytes left.
int telnetFilter(uint8_t *buf, int n) {
  int kept = 0;
  for (int k = 0; k < n; k++) {
    uint8_t b = buf[k];
    switch (telnetState) {
      case TS_DATA:
        if (b == T_IAC) {
          telnetState = TS_IAC;
        } else if (b == 0 && lastRxWasCr && !telnetRxBinary) {
          lastRxWasCr = false;  // Telnet pads a lone CR with a NUL
        } else {
          lastRxWasCr = b == '\r';
          buf[kept++] = b;
        }
        break;
      case TS_IAC:
        if (b == T_IAC) {  // a doubled 255 is one byte of data
          buf[kept++] = b;
          lastRxWasCr = false;
          telnetState = TS_DATA;
        } else if (b == T_SB) {
          telnetSubLen = 0;
          telnetState = TS_SUB;
        } else if (b >= T_WILL && b <= T_DONT) {
          telnetVerb = b;
          telnetState = TS_OPTION;
        } else {
          telnetState = TS_DATA;  // other commands need no answer
        }
        break;
      case TS_OPTION:
        telnetNegotiate(telnetVerb, b);
        telnetState = TS_DATA;
        break;
      case TS_SUB:
        if (b == T_IAC) {
          telnetState = TS_SUB_IAC;
        } else if (telnetSubLen < sizeof(telnetSub)) {
          telnetSub[telnetSubLen++] = b;
        }
        break;
      case TS_SUB_IAC:
        if (b == T_SE) {
          telnetSubDone();
          telnetState = TS_DATA;
        } else {
          telnetState = TS_SUB;
        }
        break;
    }
  }
  return kept;
}

// Sends n bytes from the PC, doubling any 255 so it is not read as the
// start of a command.
void telnetWrite(const uint8_t *buf, int n) {
  uint8_t out[512];
  int len = 0;
  for (int k = 0; k < n; k++) {
    out[len++] = buf[k];
    if (buf[k] == T_IAC) out[len++] = T_IAC;
  }
  tcp.write(out, len);
}

void serviceDataMode() {
  uint8_t buf[256];
  uint32_t guardMs = cfg.sreg[12] * 20UL;
  uint8_t escapeChar = cfg.sreg[2];  // above 127: escape turned off

  // PC to network. The characters of an escape sequence are sent on
  // like any other data, as a Hayes modem does.
  int n = pc.available();
  if (n > 0) {
    if (n > (int)sizeof(buf)) n = sizeof(buf);
    n = pc.read(buf, n);
    uint32_t now = millis();
    for (int k = 0; k < n; k++) {
      bool afterSilence = (now - lastRxMs) >= guardMs;
      if (escapeChar < 128 && buf[k] == escapeChar &&
          (plusCount > 0 || afterSilence) && plusCount < 3) {
        plusCount++;
      } else {
        plusCount = 0;
      }
      lastRxMs = now;
    }
    if (n > 0) {
      if (cfg.sreg[52] != 0) telnetWrite(buf, n);
      else tcp.write(buf, n);
    }
  }
  if (plusCount == 3 && (millis() - lastRxMs) >= guardMs) {
    plusCount = 0;
    dataMode = false;
    sendResult("OK");
    return;
  }

  // Network to PC, no faster than the UART can take it. Whatever is
  // left waits in the TCP stack, which slows the far end down.
  int room = pc.availableForWrite();
  int waiting = tcp.available();
  if (waiting > 0 && room > 0) {
    n = min(min(waiting, room), (int)sizeof(buf));
    n = tcp.read(buf, n);
    if (n > 0 && cfg.sreg[52] != 0) n = telnetFilter(buf, n);
    if (n > 0) pc.write(buf, n);
  }
}

void checkCall(bool dtrDropped) {
  if (!online) return;
  bool lost = !tcp.connected() && tcp.available() == 0;
  if (dtrDropped || lost) {
    hangUp();
    sendResult("NO CARRIER");
  }
}

// ---------------------------------------------------------------- main

void setup() {
  Serial.begin(115200);  // USB console, bench use only

  // DCD and RI inactive. DSR- is tied low on the board.
  pinMode(PIN_DCD_OUT, OUTPUT);
  digitalWrite(PIN_DCD_OUT, HIGH);
  pinMode(PIN_RI_OUT, OUTPUT);
  digitalWrite(PIN_RI_OUT, HIGH);
  pinMode(PIN_DTR_IN, INPUT);
  pinMode(PIN_LED, OUTPUT);
  sound::begin();  // drives the speaker pin low until a call is dialled
  display::begin(VERSION_LABEL, COPYRIGHT);

  pc.setRxBufferSize(4096);
  pc.setTxBufferSize(2048);
  pc.begin(DEFAULT_BAUD, SERIAL_8N1, PIN_RX, PIN_TX);
  pc.setPins(-1, -1, PIN_CTS_IN, PIN_RTS_OUT);
  pc.setHwFlowCtrlMode(UART_HW_FLOWCTRL_CTS_RTS, 64);

  setupBaudCounter();

  connectLock = xSemaphoreCreateMutex();
  prefs.begin("modem", false);
  noteRestart();
  wifiSsid = prefs.getString("ssid", "");
  wifiPass = prefs.getString("pass", "");
  otaPass = prefs.getString("ota", "");
  defaultPort = prefs.getUShort("port", DEFAULT_PORT);
  displayBrightness = min(prefs.getUChar("bright", display::BRIGHTEST), display::BRIGHTEST);
  displayFlip = prefs.getBool("flip", false);
  displayDimMinutes = min(prefs.getUShort("dim", 0), DIM_MINUTES_MAX);
  loadSettings();
  WiFi.onEvent(onWifiEvent);
  startWifi();

  Serial.printf("wifimodem ready, last restart: %s\n", resetReasonName());
}

void loop() {
  trackBaud();

  bool dtr = digitalRead(PIN_DTR_IN) == LOW;
  bool dtrDropped = lastDtr && !dtr && cfg.dtrMode == 2;
  lastDtr = dtr;

  if (dialPhase != DP_NONE) {
    serviceDial(dtrDropped);
  } else if (dataMode) {
    serviceDataMode();
  } else {
    serviceCommandMode();
  }
  checkCall(dtrDropped);
  serviceOta();
  serviceDisplay();
  digitalWrite(PIN_LED, WiFi.status() == WL_CONNECTED ? HIGH : LOW);
}
