// Speaker sounds for the modem: tones, clicks and a recorded handshake,
// played from DAC1 (GPIO25) into slot pin 25.
//
// The DAC runs at 32 kHz from DMA, fed by its own task, so sound does
// not stutter while the main loop or the WiFi stack is busy. 32 kHz is
// used because the driver's default clock cannot go below 19.6 kHz, and
// because the steps of a 32 kHz output are above hearing even without
// the RC filter. The 8 kHz recording is interpolated up to it.
//
// The DAC is only powered during a call attempt. Between calls the pin
// is a plain output driven low (see "Speaker audio" in PLAN.md). The
// output moves between 0 V and mid-scale along a ramp, which keeps the
// change from being heard as a thump.

#pragma once
#include <Arduino.h>
#include "driver/dac_continuous.h"
#include "driver/rtc_io.h"

namespace sound {

const int PIN = 25;  // DAC channel 0
const uint32_t RATE_HZ = 32000;
const int CHUNK = 256;            // samples generated at a time (8 ms)
const int RAMP_SAMPLES = 1280;    // 40 ms between 0 V and mid-scale
const int FADE_STEP = 2;          // per sample: 4 ms fade between sounds
const int DMA_BUFFERS = 6;
const int DMA_BUFFER_BYTES = 512; // 6 x 512 bytes is 48 ms of sound

enum Kind : uint8_t { OFF, ON, SILENCE, TONE, NOISE, SAMPLE };

struct Command {
  Kind kind;
  uint16_t f1;          // TONE: first frequency in Hz
  uint16_t f2;          // TONE: second frequency, 0 for a single tone
  const uint8_t *data;  // SAMPLE: 8 kHz 8-bit unsigned samples
  uint32_t len;
  uint16_t volume;      // 0 to 256
};

QueueHandle_t queue = nullptr;
int8_t sine[256];

dac_continuous_handle_t startDac() {
  dac_continuous_config_t cfg = {};
  cfg.chan_mask = DAC_CHANNEL_MASK_CH0;
  cfg.desc_num = DMA_BUFFERS;
  cfg.buf_size = DMA_BUFFER_BYTES;
  cfg.freq_hz = RATE_HZ;
  cfg.offset = 0;
  cfg.clk_src = DAC_DIGI_CLK_SRC_DEFAULT;
  cfg.chan_mode = DAC_CHANNEL_MODE_SIMUL;
  dac_continuous_handle_t dac = nullptr;
  if (dac_continuous_new_channels(&cfg, &dac) != ESP_OK) return nullptr;
  if (dac_continuous_enable(dac) != ESP_OK) {
    dac_continuous_del_channels(dac);
    return nullptr;
  }
  return dac;
}

void ramp(dac_continuous_handle_t dac, int from, int to) {
  uint8_t buf[CHUNK];
  for (int done = 0; done < RAMP_SAMPLES; done += CHUNK) {
    for (int i = 0; i < CHUNK; i++) {
      buf[i] = (uint8_t)(from + (to - from) * (done + i) / RAMP_SAMPLES);
    }
    dac_continuous_write(dac, buf, CHUNK, nullptr, -1);
  }
  memset(buf, to, CHUNK);
  dac_continuous_write(dac, buf, CHUNK, nullptr, -1);
}

void stopDac(dac_continuous_handle_t dac) {
  ramp(dac, 128, 0);
  vTaskDelay(pdMS_TO_TICKS(80));  // let the DMA buffers play out
  dac_continuous_disable(dac);
  dac_continuous_del_channels(dac);
  rtc_gpio_deinit((gpio_num_t)PIN);
  pinMode(PIN, OUTPUT);
  digitalWrite(PIN, LOW);
}

void task(void *) {
  dac_continuous_handle_t dac = nullptr;
  Command cur = {};
  Command next = {};
  bool hasNext = false;
  uint32_t phase1 = 0, phase2 = 0, inc1 = 0, inc2 = 0;
  uint32_t pos = 0;      // SAMPLE: position in quarter samples
  uint32_t noise = 0x2545F491;
  int gain = 0;          // 0 to 256, fades sounds in and out
  uint8_t buf[CHUNK];

  for (;;) {
    Command c;
    if (dac == nullptr) {
      // Asleep until a call attempt starts. Anything else is stale.
      xQueueReceive(queue, &c, portMAX_DELAY);
      if (c.kind != ON) continue;
      dac = startDac();
      if (dac == nullptr) continue;
      ramp(dac, 0, 128);
      cur.kind = SILENCE;
      hasNext = false;
      gain = 0;
      continue;
    }

    if (!hasNext && xQueueReceive(queue, &c, 0) == pdTRUE && c.kind != ON) {
      next = c;
      hasNext = true;
    }

    bool stop = false;
    for (int i = 0; i < CHUNK; i++) {
      if (hasNext) {
        // Fade the old sound out, then switch.
        if (gain > 0) {
          gain -= FADE_STEP;
        } else {
          cur = next;
          hasNext = false;
          pos = 0;
          inc1 = (uint32_t)(((uint64_t)cur.f1 << 32) / RATE_HZ);
          inc2 = (uint32_t)(((uint64_t)cur.f2 << 32) / RATE_HZ);
          if (cur.kind == OFF) stop = true;
        }
      } else if (gain < 256) {
        gain += FADE_STEP;
      }

      int s = 0;  // -127 to 127
      switch (cur.kind) {
        case TONE:
          s = sine[phase1 >> 24];
          phase1 += inc1;
          if (cur.f2 != 0) {
            s = (s + sine[phase2 >> 24]) / 2;
            phase2 += inc2;
          }
          break;
        case NOISE:
          noise ^= noise << 13;
          noise ^= noise >> 17;
          noise ^= noise << 5;
          s = (int)(noise & 0xff) - 128;
          break;
        case SAMPLE: {
          uint32_t index = pos >> 2;
          if (index + 1 < cur.len) {
            int a = (int)pgm_read_byte(cur.data + index) - 128;
            int b = (int)pgm_read_byte(cur.data + index + 1) - 128;
            s = a + (b - a) * (int)(pos & 3) / 4;
            pos++;
          }
          break;
        }
        default: break;
      }
      int out = 128 + s * gain * (int)cur.volume / 65536;
      buf[i] = (uint8_t)constrain(out, 0, 255);
    }

    if (stop) {
      stopDac(dac);
      dac = nullptr;
      continue;
    }
    dac_continuous_write(dac, buf, CHUNK, nullptr, -1);
  }
}

void begin() {
  pinMode(PIN, OUTPUT);
  digitalWrite(PIN, LOW);
  for (int i = 0; i < 256; i++) {
    sine[i] = (int8_t)lround(127.0 * sin(2.0 * PI * i / 256.0));
  }
  queue = xQueueCreate(16, sizeof(Command));
  xTaskCreatePinnedToCore(task, "sound", 4096, nullptr, 3, nullptr, 1);
}

void send(Kind kind, uint16_t volume = 0, uint16_t f1 = 0, uint16_t f2 = 0,
          const uint8_t *data = nullptr, uint32_t len = 0) {
  Command c = { kind, f1, f2, data, len, volume };
  xQueueSend(queue, &c, 0);
}

}  // namespace sound
