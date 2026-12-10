>// Phase 1 test firmware: ESP32 serial link to the 16550 on the slot.
//
// Echoes every character the PC sends, so a DOS terminal on COM1 shows
// what is typed. Three control keys run the other Phase 1 checks from
// the DOS terminal, because USB must stay unplugged while the board is
// powered from the slot:
//
//   Ctrl-R  status report: UART rate, rate measured on BAUDOUT-, DTR
//   Ctrl-B  baud tracking on/off (off at power-up, fixed 9600)
//   Ctrl-T  1 kHz test tone on the speaker pin for one second; each
//           press is one step louder (1/8, 1/4, 1/2, full, then 1/8)
//
// Pins follow the GPIO table in PLAN.md ("ESP32 side").
// Board: DOIT ESP32 DEVKIT V1 (esp32:esp32:esp32doit-devkit-v1),
// arduino-esp32 core 3.x.

#include <Arduino.h>
#include "driver/pulse_cnt.h"
#include "driver/dac_cosine.h"
#include "esp_timer.h"

// UART side of the 16550. The modem-control lines are active low.
const int PIN_RX = 16;       // from SOUT, through the 74LVC245A
const int PIN_TX = 17;       // to SIN
const int PIN_CTS_IN = 19;   // from RTS-, through the 74LVC245A
const int PIN_RTS_OUT = 18;  // to CTS-
const int PIN_DTR_IN = 34;   // from DTR-, through the 74LVC245A
const int PIN_DCD_OUT = 27;  // to DCD-
const int PIN_RI_OUT = 26;   // to RI-
const int PIN_BAUDOUT = 35;  // from BAUDOUT-, through the 74LVC245A
const int PIN_LED = 2;       // on-board LED, toggles on each received byte
// Speaker audio is DAC1 on GPIO25 (DAC_CHAN_0).

const uint32_t FIXED_BAUD = 9600;
const bool HW_FLOW_CONTROL = true;

// The 16550 runs from the slot's 1.8432 MHz clock. BAUDOUT- is that
// clock divided by the divisor the PC programmed, which is 16 times the
// baud rate.
const uint32_t UART_CLOCK_HZ = 1843200;
const uint32_t MEASURE_INTERVAL_US = 100000;
const int PCNT_HIGH_LIMIT = 20000;

const char CTRL_B = 0x02;
const char CTRL_R = 0x12;
const char CTRL_T = 0x14;

HardwareSerial &pc = Serial2;

pcnt_unit_handle_t pcntUnit = nullptr;
int lastCount = 0;
int64_t lastMeasureUs = 0;
uint32_t measuredHz = 0;      // BAUDOUT- frequency, 0 = no clock seen
uint32_t measuredBaud = 0;    // rate that frequency corresponds to
uint32_t candidateBaud = 0;   // previous measurement, for agreement
uint32_t currentBaud = FIXED_BAUD;
bool tracking = false;

dac_cosine_handle_t testTone = nullptr;
uint32_t toneEndMs = 0;
int toneLevel = 0;            // index into the tables below
const dac_cosine_atten_t TONE_ATTEN[] = {
  DAC_COSINE_ATTEN_DB_18, DAC_COSINE_ATTEN_DB_12,
  DAC_COSINE_ATTEN_DB_6, DAC_COSINE_ATTEN_DB_0};
const char *const TONE_NAME[] = {"1/8", "1/4", "1/2", "full"};

uint32_t rxBytes = 0;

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

// Sets measuredHz and measuredBaud from the pulses counted since the
// last call. Returns true when a new measurement was taken.
bool measureBaud() {
  int64_t now = esp_timer_get_time();
  int64_t elapsed = now - lastMeasureUs;
  if (elapsed < MEASURE_INTERVAL_US) return false;

  int count = 0;
  pcnt_unit_get_count(pcntUnit, &count);
  uint32_t pulses = (uint32_t)(count - lastCount);
  lastCount = count;
  lastMeasureUs = now;

  measuredHz = (uint32_t)((uint64_t)pulses * 1000000 / elapsed);
  if (measuredHz < 16) {  // below the slowest divisor: clock stopped
    measuredHz = 0;
    measuredBaud = 0;
    return true;
  }
  uint32_t divisor = (UART_CLOCK_HZ + measuredHz / 2) / measuredHz;
  if (divisor < 1) divisor = 1;
  measuredBaud = UART_CLOCK_HZ / 16 / divisor;
  return true;
}

void followBaud() {
  // Change rate only when two measurements in a row agree, so a
  // measurement that straddles the PC's divisor write is ignored.
  bool agreed = measuredBaud != 0 && measuredBaud == candidateBaud;
  candidateBaud = measuredBaud;
  if (!tracking || !agreed || measuredBaud == currentBaud) return;
  pc.flush();
  pc.updateBaudRate(measuredBaud);
  currentBaud = measuredBaud;
  Serial.printf("baud -> %lu\n", (unsigned long)currentBaud);
}

void startTone() {
  if (testTone) return;
  dac_cosine_config_t cfg = {};
  cfg.chan_id = DAC_CHAN_0;  // GPIO25
  cfg.freq_hz = 1000;
  cfg.clk_src = DAC_COSINE_CLK_SRC_DEFAULT;
  cfg.atten = TONE_ATTEN[toneLevel];
  cfg.phase = DAC_COSINE_PHASE_0;
  cfg.offset = 0;
  if (dac_cosine_new_channel(&cfg, &testTone) != ESP_OK) {
    testTone = nullptr;
    pc.print("\r\n[tone: DAC error]\r\n");
    return;
  }
  dac_cosine_start(testTone);
  toneEndMs = millis() + 1000;
  pc.printf("\r\n[tone 1 kHz, level %s]\r\n", TONE_NAME[toneLevel]);
  toneLevel = (toneLevel + 1) % 4;
}

void stopToneWhenDue() {
  if (!testTone || (int32_t)(millis() - toneEndMs) < 0) return;
  dac_cosine_stop(testTone);
  dac_cosine_del_channel(testTone);
  testTone = nullptr;
}

void report(Print &out) {
  out.printf("\r\n[uart %lu 8N1, flow control %s, tracking %s]\r\n",
             (unsigned long)currentBaud, HW_FLOW_CONTROL ? "on" : "off",
             tracking ? "on" : "off");
  if (measuredHz == 0) {
    out.print("[BAUDOUT-: no clock seen]\r\n");
  } else {
    out.printf("[BAUDOUT-: %lu Hz = %lu baud]\r\n",
               (unsigned long)measuredHz, (unsigned long)measuredBaud);
  }
  out.printf("[DTR %s, %lu bytes received]\r\n",
             digitalRead(PIN_DTR_IN) == LOW ? "on" : "off",
             (unsigned long)rxBytes);
}

void setup() {
  Serial.begin(115200);  // USB console, bench use only

  // DCD and RI inactive. DSR- is tied low on the board.
  pinMode(PIN_DCD_OUT, OUTPUT);
  digitalWrite(PIN_DCD_OUT, HIGH);
  pinMode(PIN_RI_OUT, OUTPUT);
  digitalWrite(PIN_RI_OUT, HIGH);
  pinMode(PIN_DTR_IN, INPUT);
  pinMode(PIN_LED, OUTPUT);

  pc.setRxBufferSize(1024);
  pc.setTxBufferSize(1024);
  pc.begin(FIXED_BAUD, SERIAL_8N1, PIN_RX, PIN_TX);
  if (HW_FLOW_CONTROL) {
    pc.setPins(-1, -1, PIN_CTS_IN, PIN_RTS_OUT);
    pc.setHwFlowCtrlMode(UART_HW_FLOWCTRL_CTS_RTS, 64);
  }

  setupBaudCounter();
  Serial.println("phase1-echo ready");
}

void loop() {
  // Echo only what the transmit buffer can take, so a PC that holds
  // RTS off stalls the echo and not the rest of the loop.
  while (pc.available() > 0 && pc.availableForWrite() > 0) {
    char c = (char)pc.read();
    rxBytes++;
    digitalWrite(PIN_LED, rxBytes & 1);
    if (c == CTRL_R) {
      report(pc);
    } else if (c == CTRL_B) {
      tracking = !tracking;
      pc.printf("\r\n[tracking %s]\r\n", tracking ? "on" : "off");
    } else if (c == CTRL_T) {
      startTone();
    } else {
      pc.write((uint8_t)c);
    }
  }

  if (measureBaud()) followBaud();
  stopToneWhenDue();

  // Bench use: any key on the USB console prints the report there.
  if (Serial.available() > 0) {
    while (Serial.available() > 0) Serial.read();
    report(Serial);
  }
}
