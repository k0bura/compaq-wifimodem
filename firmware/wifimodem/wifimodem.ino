// Compaq WiFi modem firmware, Phase 2: WiFi bridge.
//
// The ESP32 sits on the serial side of the 16550 and behaves as a
// Hayes-style modem whose "phone line" is a TCP connection:
//
//   AT$SSID=name   AT$PASS=password   join a WiFi network (saved)
//   ATDT host:port                    open a TCP connection (port 23 if omitted)
//   +++ (with 1 s of silence each side) back to command mode, call kept
//   ATO  return to the call           ATH  hang up
//   ATI  status                       ATE0/ATE1  command echo
//   AT$OTA=password                   allow firmware updates over WiFi
//   AT$SCAN                           list the WiFi networks in range
//
// Other standard commands (ATZ, ATM, ATL, ATX, ATSn=v, AT&x) are
// accepted and answered with OK so terminal init strings work. Dial
// sounds, dial timing and the full command set are Phase 3.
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
// Speaker output (DAC1). Sounds come in Phase 3; until then the pin is
// driven low, because a floating pin lets the wire to the slot pick up
// the serial lines and the speaker buzzes with every character.
const int PIN_SPEAKER = 25;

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

const uint16_t DEFAULT_PORT = 23;
const uint32_t CONNECT_TIMEOUT_MS = 15000;
const uint32_t ESCAPE_GUARD_MS = 1000;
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
bool otaRunning = false;
volatile int wifiFailReason = 0;  // why the last connection attempt ended

// Modem state.
bool dataMode = false;        // true: bytes go to the call, false: AT commands
bool online = false;          // a call exists (in data mode or escaped from it)
String callTarget;
bool echo = true;
int dtrMode = 2;              // AT&D: 0 ignore DTR, 2 hang up when it drops
bool lastDtr = false;
String commandLine;

// +++ escape detection.
int plusCount = 0;
uint32_t lastRxMs = 0;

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
      tcp.stop();
      digitalWrite(PIN_DCD_OUT, HIGH);
    });
    ArduinoOTA.begin();
    otaRunning = true;
  }
  ArduinoOTA.handle();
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

// ---------------------------------------------------------------- modem

void sendResult(const char *text) {
  pc.printf("\r\n%s\r\n", text);
}

void enterDataMode() {
  pc.printf("\r\nCONNECT %lu\r\n", (unsigned long)currentBaud);
  digitalWrite(PIN_DCD_OUT, LOW);
  dataMode = true;
  plusCount = 0;
  lastRxMs = millis();
}

void hangUp() {
  tcp.stop();
  digitalWrite(PIN_DCD_OUT, HIGH);
  online = false;
  dataMode = false;
  callTarget = "";
}

void dial(String target) {
  target.trim();
  // The first letter after D is the tone/pulse modifier, as on a Hayes
  // modem, so hosts are dialled with ATDT.
  if (target.length() > 0 && (toupper(target[0]) == 'T' || toupper(target[0]) == 'P')) {
    target.remove(0, 1);
  }
  target.replace("\"", "");
  target.trim();
  if (target.isEmpty()) {
    sendResult("ERROR");
    return;
  }
  if (WiFi.status() != WL_CONNECTED) {
    sendResult("NO DIALTONE");
    return;
  }
  if (online) hangUp();

  String host = target;
  uint16_t port = DEFAULT_PORT;
  int colon = target.lastIndexOf(':');
  if (colon > 0) {
    host = target.substring(0, colon);
    long p = target.substring(colon + 1).toInt();
    if (p < 1 || p > 65535) {
      sendResult("ERROR");
      return;
    }
    port = (uint16_t)p;
  }

  if (!tcp.connect(host.c_str(), port, CONNECT_TIMEOUT_MS)) {
    sendResult("NO CARRIER");
    return;
  }
  tcp.setNoDelay(true);
  online = true;
  callTarget = host + ":" + String(port);
  enterDataMode();
}

void printInfo() {
  pc.print("\r\nCompaq WiFi modem, phase 2\r\n");
  if (wifiSsid.isEmpty()) {
    pc.print("WiFi: not set up (AT$SSID=name, AT$PASS=password)\r\n");
  } else if (WiFi.status() == WL_CONNECTED) {
    pc.printf("WiFi: %s, IP %s, channel %d, signal %d dBm\r\n",
              wifiSsid.c_str(), WiFi.localIP().toString().c_str(),
              (int)WiFi.channel(), (int)WiFi.RSSI());
  } else {
    pc.printf("WiFi: %s, not connected (%s)\r\n", wifiSsid.c_str(),
              wifiFailText().c_str());
  }
  if (measuredHz == 0) {
    pc.printf("Serial: %lu baud (no clock seen on BAUDOUT-)\r\n",
              (unsigned long)currentBaud);
  } else {
    pc.printf("Serial: %lu baud (BAUDOUT- %lu Hz)\r\n",
              (unsigned long)currentBaud, (unsigned long)measuredHz);
  }
  if (online) {
    pc.printf("Call: connected to %s\r\n", callTarget.c_str());
  } else {
    pc.print("Call: none\r\n");
  }
  pc.printf("Updates over WiFi: %s\r\n", otaRunning ? "on" : "off");
  pc.printf("Last restart: %s\r\n", resetReasonName());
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
  for (int k = 0; k < found && k < 20; k++) {
    pc.printf("%4d dBm  ch %2d  %s  %s\r\n", (int)WiFi.RSSI(k),
              (int)WiFi.channel(k),
              WiFi.encryptionType(k) == WIFI_AUTH_OPEN ? "open  " : "secure",
              WiFi.SSID(k).c_str());
  }
  WiFi.scanDelete();
  startWifi();
}

// AT$ commands take the rest of the line as their value, so SSIDs and
// passwords can contain any character.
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
      int value = readNumber(up, i);
      if (sub == 'D') dtrMode = value;
      continue;  // other & commands are accepted and ignored
    }
    if (c == 'S') {
      readNumber(up, i);
      if (i < up.length() && up[i] == '=') {
        i++;
        readNumber(up, i);
      } else if (i < up.length() && up[i] == '?') {
        i++;
        pc.print("\r\n000\r\n");
      }
      continue;  // S registers are not implemented yet
    }
    if (!isalpha(c)) {
      result = "ERROR";
      break;
    }
    int value = readNumber(up, i);
    switch (c) {
      case 'E': echo = value != 0; break;
      case 'H': hangUp(); break;
      case 'I': printInfo(); break;
      case 'Z':
        hangUp();
        echo = true;
        dtrMode = 2;
        break;
      case 'O':
        if (online && tcp.connected()) {
          enterDataMode();
          return;
        }
        sendResult("NO CARRIER");
        return;
      default: break;  // L, M, Q, V, X and the rest: accepted, ignored
    }
  }
  sendResult(result);
}

void serviceCommandMode() {
  while (pc.available() > 0 && pc.availableForWrite() > 8) {
    char c = (char)pc.read();
    if (c == '\r') {
      if (echo) pc.write('\r');
      String line = commandLine;
      commandLine = "";
      runCommandLine(line);
      if (dataMode) return;
    } else if (c == '\b' || c == 0x7f) {
      if (commandLine.length() > 0) {
        commandLine.remove(commandLine.length() - 1);
        if (echo) pc.print("\b \b");
      }
    } else if (c >= ' ' && commandLine.length() < MAX_COMMAND_LEN) {
      commandLine += c;
      if (echo) pc.write((uint8_t)c);
    }
  }
}

void serviceDataMode() {
  uint8_t buf[256];

  // PC to network. The pluses of an escape sequence are sent on like
  // any other data, as a Hayes modem does.
  int n = pc.available();
  if (n > 0) {
    if (n > (int)sizeof(buf)) n = sizeof(buf);
    n = pc.read(buf, n);
    uint32_t now = millis();
    for (int k = 0; k < n; k++) {
      bool afterSilence = (now - lastRxMs) >= ESCAPE_GUARD_MS;
      if (buf[k] == '+' && (plusCount > 0 || afterSilence) && plusCount < 3) {
        plusCount++;
      } else {
        plusCount = 0;
      }
      lastRxMs = now;
    }
    if (n > 0) tcp.write(buf, n);
  }
  if (plusCount == 3 && (millis() - lastRxMs) >= ESCAPE_GUARD_MS) {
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
    if (n > 0) pc.write(buf, n);
  }
}

void checkCall() {
  if (!online) return;
  bool dtr = digitalRead(PIN_DTR_IN) == LOW;
  bool dtrDropped = lastDtr && !dtr && dtrMode == 2;
  lastDtr = dtr;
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
  pinMode(PIN_SPEAKER, OUTPUT);
  digitalWrite(PIN_SPEAKER, LOW);

  pc.setRxBufferSize(4096);
  pc.setTxBufferSize(2048);
  pc.begin(DEFAULT_BAUD, SERIAL_8N1, PIN_RX, PIN_TX);
  pc.setPins(-1, -1, PIN_CTS_IN, PIN_RTS_OUT);
  pc.setHwFlowCtrlMode(UART_HW_FLOWCTRL_CTS_RTS, 64);

  setupBaudCounter();

  prefs.begin("modem", false);
  wifiSsid = prefs.getString("ssid", "");
  wifiPass = prefs.getString("pass", "");
  otaPass = prefs.getString("ota", "");
  WiFi.onEvent(onWifiEvent);
  startWifi();

  Serial.printf("wifimodem ready, last restart: %s\n", resetReasonName());
}

void loop() {
  trackBaud();
  if (dataMode) {
    serviceDataMode();
  } else {
    serviceCommandMode();
  }
  checkCall();
  serviceOta();
  digitalWrite(PIN_LED, WiFi.status() == WL_CONNECTED ? HIGH : LOW);
}
