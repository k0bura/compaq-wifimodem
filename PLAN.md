# ESP32 WiFi Modem for Compaq Enhanced Options Slot

## Goal

A Hayes-compatible WiFi modem card for the Compaq Portable 486c's 50-pin
Enhanced Options Slot, bridging AT commands to WiFi/TCP connections.

## Architecture

```
486c slot (5V, ISA timing) <--> 16C550 UART <--serial, TTL--> ESP32 <--> WiFi
```

A real 16C550 UART sits on the bus and the ESP32 sits on its serial side,
in the place a modem data pump would occupy. The UART handles all bus
timing, register behaviour, FIFOs and interrupts in hardware, so the ESP32
firmware is an ordinary serial-to-WiFi modem with no real-time bus work.

This replaces the earlier plan of having the ESP32 emulate the 16550
registers directly on the bus. See "Alternative Not Chosen" for why.

---

### How this compares with the original Compaq modem

The original card (Compaq 9600 bps modem, spare 125925-001) has the same
partition:

| Original | This design |
|----------|-------------|
| Compaq host-interface ASIC (125905-003) next to the connector | 16C550 |
| Controller CPU + 27C220 firmware EPROM + 2x 32K SRAM + EEPROM | ESP32 (flash, RAM, NVS) |
| AT&T DSP16A data pump, codec, line interface | ESP32 WiFi |

The original keeps the bus interface in dedicated hardware and the modem
logic in a separate processor behind it, with no buffers between the
connector and the ASIC and no jumpers for COM port selection. It has no
discrete UART; the ASIC presents the UART registers itself. See the
reference file for the component list.

---

## Sources and Confidence

The 486c manual (Appendix D) gives only pin numbers and terse signal names.
Signal directions, polarities and functions in this plan come from the
LTE Lite guide (`reference/8977986.pdf`, section 6.4), which documents a
50-pin enhanced option slot whose pin numbers match the 486c's
signal-for-signal.

**Assumption:** the two slots are the same interface. This is an inference
from the matching pinouts and is not yet confirmed on the 486c. Phase 0a
exists to confirm it before anything drives the bus.

See `reference/Compaq_Enhanced_Options_Slot_Reference.md` for the full pin
table.

---

## Bus Summary

Directions are from the card's point of view.

| What | Pins | Dir | Details |
|------|------|-----|---------|
| Data bus | 2-9 (D0-D7) | I/O | 8 bits is all a UART needs. D8-D15 (29-36) unused. |
| Address | 18 (A0), 19 (A1), 20 (A2) | In | Register select. Pin 18 is A0, "Add 1" is A1, "Add 2" is A2. |
| Upper address | 37-43 (A3-A9) | In | Only needed if SLOT CS- turns out not to be pre-decoded. |
| SLOT CS- ("Select") | 10 | In | Active low. On the LTE Lite the system pre-decodes this as COM1/COM2. |
| IOR-, IOW- | 12, 11 | In | Active low, ISA timing. |
| SLOT IOEN- | 49 | **Out** | Active low. Card tells the system it has a valid address decode. The original modem leaves it unconnected. |
| SLOT IRQA ("IRQ") | 13 | Out | System maps it to IRQ3 or IRQ4. |
| SLOT RST | 17 | In | Reset, active high (as ISA RESET DRV). Idles low on the 486c (0.16 V, measured 2026-11-30). |
| COMMCLK ("Mclock") | 21 | In | 1.8432 MHz UART clock (LTE Lite). The 486c System I/O board has a 1.8432 MHz oscillator (Y2), and pin 21 carries a running clock (2.4 V DC average, measured 2026-11-30). |
| DMA | 28 | In | High during DMA cycles (acts as ISA AEN). Only needed for own decode. |
| MSPKDRV ("SPKDRV") | 25 | Out | Audio to the system speaker, 5 V RMS max into 10K (LTE Lite). Carries the dial and connect sounds; see "Speaker audio". Confirmed to reach the 486c's speaker (2026-12-09). |
| +5V | 15, 16 | — | 350 mA total (LTE Lite figure). |
| GND | 1, 26, 27 | — | Only three grounds. Keep wiring short. |

Not used: BUSRDY- (14; the 16550 is fast enough without wait states),
WAKEUP- (23, leave unconnected), SLOT ON (24), remaining DMA signals,
SLOT IRQB (46), I/O16- (47).

---

## Hardware Design

### UART

16C550 powered at 5V, so the bus side needs no level shifting.
The part is the TL16C550CFN (PLCC-44), for both breadboarding and the
final card. The DIP-40 version (TL16C550CN) is obsolete.

For breadboarding the chip sits in a "PLCC44-DIP40 V2.0" programmer
adapter (on hand), which has two jumpers marked "flash" and "51". Set
both to "51". The wiring the 16550 needs leaves out PLCC pins 1, 12, 23
and 34, which are unconnected on the chip:

| DIP-40 pin | PLCC-44 pin |
|------------|-------------|
| 1-10 | 2-11 |
| 11-20 | 13-22 |
| 21-30 | 24-33 |
| 31-40 | 35-44 |

With that wiring the adapter's DIP pins follow the standard DIP-40 16550
pinout. The table agrees with the N and FN pin columns of the TI
datasheet (`reference/datasheets/tl16c550c.pdf`) for all 40 pins.
**Not yet verified on the adapter:** check all 40 pins for continuity
against this table with the socket empty before fitting a chip. Power
and ground are DIP 40 and DIP 20.

| 16550 pin | Connects to | Notes |
|-----------|-------------|-------|
| D0-D7 | Slot 2-9 | Direct |
| A0, A1, A2 | Slot 18, 19, 20 | |
| CS2- | Slot 10 (SLOT CS-) | If pre-decoded. Otherwise from own decoder (below) |
| CS0, CS1 | +5V | |
| RD- | Slot 12 (IOR-) | |
| WR- | Slot 11 (IOW-) | |
| RD, WR, ADS- | GND | Unused alternate-polarity strobes |
| MR | Slot 17 (SLOT RST) | Direct. MR is active high and SLOT RST idles low (measured) |
| XIN | Slot 21 (COMMCLK) | XOUT open. Fallback: 1.8432 MHz oscillator on the card. XIN needs a high level of at least 0.7 VCC (3.5 V); see "Clock level" below |
| BAUDOUT- | RCLK | Also to the ESP32 for baud tracking (level shifted) |
| INTRPT | Slot 13 via 74HCT125 | Buffer enabled by OUT2-, the PC convention |
| OUT2- | 74HCT125 enable | |
| SOUT, RTS-, DTR- | ESP32 inputs | 5V outputs, must be level shifted down |
| SIN, CTS-, DSR-, DCD-, RI- | ESP32 outputs | 3.3V drive meets the 16550's TTL input thresholds directly |

### Clock level on XIN

At 5 V the TL16C550C's XIN input needs at least 0.7 VCC (3.5 V) for a
high and at most 0.3 VCC (1.5 V) for a low. Every other input accepts
TTL levels (2 V / 0.8 V). COMMCLK on slot pin 21 reads 2.4 V DC on a
multimeter (2026-11-30). For a 50% duty clock that implies a swing of
about 0 to 4.8 V, which meets the 3.5 V requirement; this is an estimate
from the average, not a scope measurement. Connect pin 21 straight to
XIN. The fallback oscillator (ECS-100AX-018, a TTL part) only guarantees
2.4 V.

If the UART misbehaves at the echo test, or the oscillator is used, pass the clock through a spare
74HCT125 section, which takes TTL levels in and drives rail to rail:
clock to pin 5 (2A), pin 4 (2OE-) to ground, pin 6 (2Y) to XIN.

### Glue logic

- Parts: SN74HCT125N (DIP-14); the SN74AHCT125N is an equivalent
  substitute. Tie unused buffer inputs to ground and their enables to +5V.
- **IRQ gate:** one 74HCT125 section, input INTRPT, enable OUT2-, output to pin 13.
- **IOEN-:** leave slot pin 49 unconnected, copying the original modem
  (see "Tracing results"). Fallback if reads return `FF`: a 74HCT125
  section driving pin 49 low while SLOT CS- is low.
- **Own address decode (not expected to be needed; the original modem
  has none, see "Tracing results"):**
  compare A3-A9 against 0x2F8 with pin 28 (DMA) low, using a 74HCT688
  (CD74HCT688E, DIP-20) or a GAL, and feed the result to CS2- and IOEN-.
- **Reset inverter:** not needed. SLOT RST idles low on the 486c, so it
  connects straight to MR.

### ESP32 side

All 5V-to-ESP32 signals go through an SN74LVC245AN (DIP-20, on hand)
powered at **3.3V** (5V-tolerant inputs, 3.3V outputs). ESP32 GPIOs are
not 5V tolerant. Do not use 74HCT parts powered at 5V for this direction.
A 74LVC125 or 74LVC244 would do the same job.

| 74LVC245A pin | Connects to |
|---------------|-------------|
| 20 (VCC) | 3.3V from the ESP32 board, 100 nF to ground |
| 10 (GND) | Ground |
| 1 (DIR) | 3.3V (direction A to B) |
| 19 (OE-) | Ground (always enabled) |
| 2-5 (A1-A4) | 16550 SOUT, RTS-, DTR-, BAUDOUT- |
| 18-15 (B1-B4) | The matching ESP32 inputs |
| 6-9 (A5-A8) | Ground (unused) |
| 14-11 (B5-B8) | Unconnected |

These pin numbers match the TI datasheet
(`reference/datasheets/sn74lvc245a.pdf`).

GPIO assignment, chosen for the prototyping board (a Hosyond 30-pin
ESP-WROOM-32 board with CP2102, DOIT DevKit V1 layout; pinout image in
`reference/datasheets/esp32-devkit-30pin-pinout.png`). The firmware is
not written yet, so these can still change. They avoid the strapping
pins (0, 2, 5, 12, 15); 34 and 35 are input-only.

| Signal | 16550 DIP pin | ESP32 GPIO (board label) | ESP32 function | Direction | Level shift |
|--------|---------------|--------------------------|----------------|-----------|-------------|
| SOUT | 11 | 16 (RX2) | UART2 RX | In | 74LVC |
| SIN | 10 | 17 (TX2) | UART2 TX | Out | None |
| RTS- | 32 | 19 (D19) | UART2 CTS | In | 74LVC |
| CTS- | 36 | 18 (D18) | UART2 RTS | Out | None |
| DTR- | 33 | 34 (D34) | GPIO | In | 74LVC |
| DCD- | 38 | 27 (D27) | GPIO | Out | None |
| RI- | 39 | 26 (D26) | GPIO | Out | None |
| BAUDOUT- | 15 | 35 (D35) | Pulse counter | In | 74LVC |
| Speaker audio | — | 25 (D25) | DAC1 | Out | None (RC filter and coupling capacitor to slot pin 25) |
| OLED SDA | — | 21 (D21) | I2C | In/out | None (3.3V bus) |
| OLED SCL | — | 22 (D22) | I2C | Out | None (3.3V bus) |

DSR- (DIP pin 37) is tied low (modem always ready). Note that DSR- is
pin 37 and DCD- pin 38 on the DIP-40 pinout. Total: 11 GPIOs, 8 for the
UART side, 2 for the status display and 1 for speaker audio. UART2 keeps
UART0 and the USB console free for debugging.

GPIO25 and GPIO26 are the ESP32's only two DAC outputs. DCD- moved from
GPIO25 to GPIO27 (2026-12-01) to free DAC1 for speaker audio.

The prototyping board's module has a PCB antenna only. The final card
uses a solder-on module with a U.FL connector (ESP32-WROOM-32UE, the
current version of the ESP32-WROOM-32U), which has the same GPIOs. It
must be a version without PSRAM (-N4, -N8 or -N16): on the -R2 versions
GPIO16 is taken by the PSRAM, and the firmware receives on GPIO16.

### Breadboard wiring

`hardware/breadboard/breadboard-wiring.html` is the pin-by-pin wiring
diagram for Phases 0b and 1: pin maps for the breakout header, the
16550, the 74HCT125, the 74LVC245A and the ESP32, and a wire list to
tick off. Open it in a browser. The 16550, 74HCT125 and 74LVC245A pin
numbers in it were checked against the datasheets in
`reference/datasheets/` on 2026-11-12.

The serial side is TTL-level and non-inverted (idle high, modem-control
lines active low), which matches the ESP32 UART directly. No RS-232
transceiver is involved.

### Baud rate tracking

DOS software sets the baud rate by programming the 16550's divisor, which
the ESP32 cannot see. BAUDOUT- outputs 16x the programmed baud rate, so
the ESP32 measures its frequency with the pulse counter and sets its own
UART to match. Maximum is 115200 with the 1.8432 MHz clock (BAUDOUT- at
1.8432 MHz).

Early phases can skip this and use a fixed rate on both sides.

### Speaker audio (MSPKDRV)

Slot pin 25 lets the card play audio through the system speaker, as the
original modem did for dial and handshake sounds. The card uses it for
the same purpose: dial tone, tone dialling, ringback and a
handshake sound (see "Dialling sequence" in Phase 3).

**Confirmed on the 486c (2026-12-09):** a 1 kHz tone from DAC1 into
pin 25 plays through the system speaker and gets louder with each
amplitude step (see "Speaker path results" in Phase 1). The electrical
figures are still only the LTE Lite guide's: an input to the system,
5 V RMS maximum into 10K.

Source: ESP32 DAC1 on GPIO25. The DAC is 8-bit and swings 0 to 3.3 V,
about 1.1 V RMS for a full-scale sine, well inside the 5 V RMS limit.
A DAC is used instead of a PWM pin because tone dialling is two sine
waves summed and the handshake sound is close to noise; neither is a
square wave.

```
GPIO25 --[ R1 1K ]--+--[ C2 1 uF ]--> slot pin 25
                    |
                 [ C1 47 nF ]
                    |
                   GND
```

- R1 and C1 are a low-pass filter at about 3.4 kHz, which removes the
  steps of an 8 kHz sample rate.
- C2 blocks DC in both directions: the DAC idles at mid-scale, and the
  DC level the 486c puts on pin 25 has not been measured. Use a film or
  ceramic capacitor, which has no polarity. Into 10K the low corner is
  about 15 Hz.
- Volume is set in firmware by scaling the samples (`ATL`). For
  breadboarding, a 10K trimmer in place of R1 finds the right level;
  change C1 to keep the corner if R1 changes for good.
- When no sound is playing the pin is driven low, not left floating
  and not left at the DAC's mid-scale. A floating pin lets the wire to
  the slot pick up the serial lines: with the Phase 2 firmware and a
  direct wire, the speaker buzzed quietly whenever text arrived
  (2026-12-09). Driving it low also keeps 3.3 V rail noise from WiFi
  transmit bursts off the speaker. C1 at the slot end of R1 shunts
  what is still picked up.

Firmware (`firmware/wifimodem/sound.h`): the DAC runs at 32 kHz in its
DMA mode, fed by its own task, so sound does not stutter while the TCP
connection is being opened. 32 kHz is used because the DAC driver's
default clock cannot go below 19.6 kHz; it also puts the output steps
above hearing, which matters while R1 and C1 are not fitted. The
call-progress tones are synthesised (dial tone 350 + 440 Hz, ringback
440 + 480 Hz, the standard DTMF pairs). The
handshake is a recording held in flash at 8 kHz, 8 bits (71 KB for
8.8 s) and interpolated up to 32 kHz. The DAC is powered only during a
call attempt, and the output moves between 0 V and mid-scale along a
40 ms ramp so that switching it is not heard as a thump.

The recording is `sounds/0015.WAV` (the 9600 bps connect sound) from
[mecparts/RetroWiFiModem](https://github.com/mecparts/RetroWiFiModem),
converted by `firmware/tools/wav2header.py` into
`firmware/wifimodem/handshake.h`. That project is under GPL-3.0, so
this one file is not covered by this repository's public-domain
dedication. To use a different recording, run the script on it and
rebuild.

Breadboard state (2026-12-11): a 100 nF capacitor in series, with R1
and C1 not fitted. Into 10K that passes sound above about 160 Hz, which
covers every sound the modem makes.

### Rear panel: antenna and status display

The case has an opening for the original modem's two phone jacks. The
card reuses it: an antenna jack stands where one telephone jack was and
a status lamp where the other was (decided 2026-12-22). The status
display does not use the opening: it sits in a cut-out in the case's
side plastic, near the card (decided 2026-12-14; before that it was to
be an external box on a cable from a jack in the opening).

What is known of the opening (2026-12-23):

- The front of the modem's two-jack block is 25 mm wide (the user's
  calipers, 2026-12-23) and runs from 21.4 to 46.4 mm from the card's
  far edge, with the wall between the two jacks at 33.9 mm, so the two
  openings' centre lines are 27.65 and 40.15 mm from the far edge. The
  46.4 mm end is from two photos of the modem taken from the rear, in
  which the card's rear edge shows on both sides of the jacks; the user
  laid the modem on a print and found that end right (2026-12-23). The
  same photos had the other end at 20.4 mm, 1 mm too far out, which put
  the antenna jack 0.5 mm too near the far edge for a day.
- The telephone jacks end about level with the card's rear edge: their
  faces are between 0 and 1.3 mm past it. That is from the same two
  photos and is not yet checked against the modem.
- The outside of the machine's back is about 5 mm beyond the jacks'
  faces (the user's figure), and a sliding door there covers the
  openings. The door has to shut when the antenna is unscrewed
  (the user, 2026-12-22), so nothing fixed to the card may reach
  farther back than the telephone jacks did.
- The opening in the machine's back is 14 mm high and 25 mm wide (the
  user's measurement, 2026-12-23): one opening for both jacks, as wide
  as the jack block's front. The user's antenna, with the plastic
  knuckle it is screwed on by, fills one jack's half of it, 12.5 mm
  wide, so the antenna jack's barrel has to be in the middle of that
  half (the user, 2026-12-23).
- Not measured: where the opening is in height against the card, the
  knuckle's diameter, and where the door runs within those 5 mm.

A first placement on 2026-12-22 had the jack's barrel 15 mm and the
lamp 9 mm past the rear edge, from an overhang of "about 7 mm" read off
the top-view photos. That figure was wrong: the photos were taken with
the phone's wide lens from about 10 cm, and a 12 mm tall jack block
leans outward by several millimetres in such a picture. Read heights
and overhangs from the rear and side views, not from the top views.

**Antenna**

- Use an ESP32 module with a U.FL (IPEX) antenna connector instead of a
  PCB antenna: ESP32-WROOM-32U, or the DevKitC-32U dev board. A PCB
  antenna inside the case would sit behind the machine's shielding.
- The antenna jack is on the card (decided 2026-12-22; until then it
  was to be a U.FL to RP-SMA bulkhead pigtail held by the plate alone):
  J4, a right-angle through-hole RP-SMA jack of the plain kind, with
  four legs on a 5.08 mm square and a barrel of about 8 mm: Amphenol
  RF 132136RP, or TE/Linx CONREVSMA002 (both drawings read
  2026-12-23, see below).
  The long bulkhead kind (Amphenol RF 132203RP, barrel 15 mm) was on
  the card for a few hours on 2026-12-22 and reached far out of the
  machine's back.
- J4 stands in the place of the telephone jack nearer the far edge, on
  that jack's centre line exactly (27.65 mm from the far edge; until
  2026-12-23 it was 0.1 mm off, on the router's lattice), and is set back
  onto the card: its pin is 11.2 mm from the rear edge, so that its
  barrel ends 0.4 mm past the edge (0.5 mm with the Linx part), where
  the telephone jack's face was. The antenna's nut then sits inside
  the machine's back and the
  antenna itself sticks out; with the antenna off, nothing is in the
  door's way.
- The card is whole under the barrel, and the antenna screws straight
  onto the jack. A cut-out was there from 2026-12-22 (6.7 mm deep,
  12.5 mm wide at the end) for the antenna's nut; the user had it
  taken out on 2026-12-23, when the jack's drawings had been read: the
  barrel's centre line is 6.4 mm over the card (6.6 mm with the Linx
  part), so a 5/16 in hexagon nut, 9.2 mm across its corners, clears
  the card by 1.8 mm, and anything up to 12.7 mm across clears it.
  The margin for the user's antenna is thin: a knuckle that fills
  12.5 mm leaves 0.1 mm, its diameter has not been measured, and the
  drawing's tolerances allow the barrel's height about half a
  millimetre either way. So where the cut-out was (from 4.5 mm in
  front of the jack's pin to the rear edge, 12.5 mm wide) the card
  carries no tracks and no parts, only ground copper, and a cut-out
  can still be filed there.
- In height the barrel is in the middle of the 14 mm opening if the
  card's top side is 0.6 mm above the opening's lower edge (0.4 mm
  with the Linx part). That is not measured. If the telephone jacks,
  12 to 13 mm high on the card, stood wholly inside the same opening,
  the card's top side is between 0 and 2 mm above that edge. The jack
  can be raised with a shim under its body (its legs are 3.9 mm long);
  it cannot be lowered.
- The footprint is KiCad's for Amphenol's 901-143, a plain SMA jack of
  this shape. Both parts' drawings were read on 2026-12-23 (Amphenol
  drawing 132136RP.DWG rev B; Linx drawing CONREVSMA002 rev D; the
  user downloaded them, the makers' pages refuse to be fetched), and
  both fit it:

  | | Footprint | 132136RP | CONREVSMA002 |
  |---|---|---|---|
  | Legs | holes 1.7 mm on a 5.08 mm square | 1.02 mm square on a 5.08 mm square; the drawing's own holes are 1.7 mm | 1.00 mm square on a 5.10 mm square; its holes 1.5 mm |
  | Centre pin | hole 1.5 mm | 1.27 mm; its hole 1.5 mm | 1.25 mm; its hole 1.4 mm |
  | Body | KiCad's draws a board edge 4.5 mm in front of the pin; left out here | 7.00 mm square, so 3.5 mm in front of the pin | 7.00 mm square |
  | Pin to the barrel's end | | 11.6 mm (15.10 mm overall) | 11.7 mm (15.20 mm overall) |
  | Barrel's centre line over the card | | 6.4 mm (6.36) | 6.6 mm |
  | Top of the body over the card | | 9.9 mm | 10.0 mm |
  | Legs and pin under the body | | 3.9 mm | 3.9 mm |

  The Amphenol part is the first choice: its drawing asks for exactly
  the footprint's holes. The Linx part's legs are 0.02 mm farther
  apart, far less than the play in the holes. Both are 1/4-36 threaded
  with the RP-SMA contact. On a 1.6 mm
  card the legs and the pin stand 2.3 mm out of the solder side: trim
  them (see "Card board", the room under the solder side).
- The module's antenna connector is a U.FL on top of the module, so the
  card also has a U.FL socket, J5 (Hirose U.FL-R-SMT-1, the one
  surface-mount part besides the module), 10 mm from J4 toward the far
  edge, and a short U.FL to U.FL cable joins the module to it. The
  track from J5 to J4 is 8.6 mm long and 1.2 mm wide with ground on both
  sides of it and on the other side of the board. At that length its
  width matters little.
- This jack has no nut of its own, so a plate over the opening cannot
  be clamped by it, and the antenna's leverage goes into the jack's
  five solder joints. The user's antenna fills its half of the opening,
  which leaves little or no room for a printed piece round it; a piece
  in the lamp's half has to stay clear of the door.
- The jack's shell is card ground. If anything metal joins it to the
  chassis, check that with a multimeter so it is a known connection.

**Status lamp**

- D1, a 5 mm RGB lamp with four leads and a common cathode, in the
  other telephone jack's place (decided 2026-12-22), 0.3 mm from that
  jack's centre line (40.5 mm from the far edge; the line falls midway
  between two points of the router's lattice). Its leads are bent a right
  angle so that it lies on the card and points to the rear, its tip
  about level with the rear edge (0.4 mm past it on the drawing), where
  the telephone jack's face was. How far it reaches, and how high over
  the card it lies, is set when the leads are bent.
- A right-angle light pipe over a surface-mount lamp was the other way
  to do it; the bent lamp needs no special part and is through-hole
  like the rest.
- It replaces the single WiFi light the first schematic had. GPIO2,
  which the firmware already lights while WiFi is connected, drives the
  colour on pin 3 through 220 ohm, so the lamp works as that light with
  the firmware as it is. GPIO32 drives pin 1 (red, 1K) and GPIO33 pin 4
  (220 ohm). Pin 2, the longest lead, is the cathode. Which of pins 3
  and 4 is green and which is blue differs between makers: check the
  lamp, and let the firmware name them.
- Firmware for the colours is still to write. All three pins can do
  PWM.
- To check on the bench before trusting the values: green and blue want
  about 3 V, so from a 3.3 V pin they get little current (about 1 to
  2 mA with 220 ohm) and may be dim. Lower the two resistors if so; red
  has room to spare.

**Status display**

- SSD1306 I2C OLED module, 128x64: the 0.96" one on hand (see "Status
  display" under Phase 4), kept for the final design (decided
  2026-12-14).
- It is mounted in the machine: glued into a cut-out in the case's side
  plastic near the card, and joined to the card by a cable of about 3 to
  4 inches (10 cm). I2C at 400 kHz (since firmware 0.12.1; 100 kHz
  before), which that cable has yet to be tried with.
- Laid out like the WiModem232 Pro's display (decided 2026-12-14): one
  large word for what the modem is doing, the SSID at the bottom left
  and the baud rate at the bottom right. A small line at the top says
  where a call goes. Signal strength and the IP address are left to
  `ATI`.
- On the card the port is a 4-pin 0.1 inch header, J2, with its pins in
  the order of the module's own header: 1 GND, 2 3.3V, 3 SCL, 4 SDA. The
  cable is four wires straight through, pin 1 to pin 1.
- 3.3V comes from the card's regulator. The display draws about 20 mA,
  which counts against the slot's 350 mA.
- Each line has a 100 ohm series resistor and a 4.7K pull-up to 3.3V on
  the card. The lines stay inside the case, so they have no ESD diodes.
- Not decided: the connector. A plain header takes a jumper-wire cable,
  which can go on reversed and can work loose in a machine that is
  carried around; a keyed, latching type (a 4-pin JST-XH has nearly the
  same 2.5 mm pitch) avoids both. At the display end the wires can be
  soldered to the module's four pads in place of its header, which
  keeps the module thin where it is glued in.
- The firmware must run normally with no display attached.
- USB was considered for this and rejected: the ESP32 has no native USB,
  and connecting the dev board's USB while slot-powered backfeeds the
  Compaq's 5V rail (see Power).

### Power

- ESP32 dev board's 5V/VIN pin fed from slot pins 15/16.
- Add bulk capacitance (470 uF or more) near the ESP32 and reduce WiFi TX
  power; transmit bursts can exceed the 350 mA budget.
- **Never connect USB to the dev board while it is powered from the slot**
  (backfeeds the Compaq's 5V rail). Flash it out of the machine, or cut
  the USB 5V line on the debug cable.

### Physical connection

- System side (J22 on the System I/O board): shrouded 2x25 male pin
  header, 1.27 mm pitch, pins pointing up. The shroud is keyed, so
  generic 1.27 mm sockets and off-the-shelf pitch adapters do not fit.
  The breakout must carry the original receptacle.
- Card side: 2x25 female receptacle, 1.27 mm pitch, mounted at the card's
  bottom edge. One has been desoldered from an original modem and is on hand.
- **Pin numbering is odd/even across the two rows** (1 and 2 side by side
  at one end, 49 and 50 at the other), per the silkscreen on the original
  modem at both connector positions (J1 and J4). Confirm that this matches
  the manual's pin numbers by checking that pads 1, 26 and 27 are ground
  and 15 and 16 are joined, on the modem PCB with a multimeter.
- The original modem has two 50-pin connector positions: J1 (on the short
  edge opposite the phone jacks, still fitted) and J4 (along a long edge,
  desoldered, receptacle on hand). **J4 is the one the 486c uses**: the
  modem stands upright on its long edge, perpendicular to the System I/O
  board, with the phone jacks facing the rear of the machine. J4's
  receptacle is right-angle, opening downward along the board plane.
- A replacement card or breakout therefore also stands upright on J22 and
  should stay within the modem's outline.
- **Receptacle footprint:** 2 x 25 through-hole on a plain 1.27 mm x
  1.27 mm grid (no stagger). Established by fit: the bare receptacle
  seats in a Proto-Advantage SBBTH127P board (1.27 mm grid, 0.64 mm
  plated holes, 1.0 mm pads). Use 0.65 mm finished holes and 1.0 mm pads.
- **Mounting side and numbering:** on the modem the receptacle body is
  on the top side, the side with the J4 silkscreen, the PLCC socket and
  the phone jacks (`reference/photos/modem-top-both-connectors.jpg`).
  Seen from the top side with the J4 edge at the bottom, pins 1 and 2
  are at the left (the J1 end) and 49 and 50 at the right (the jack
  end); odd pins are the row farther from the board edge and even pins
  the row nearer the edge. Copy this arrangement exactly, with the body
  on the same side, and the numbering comes out right. With the body on
  the other side every pin lands on a wrong contact.
  Corrected 2026-12-21: until then this file said the body is on the
  bottom side, and the breakout's silkscreen and `gen_breakout.py` still
  say so ("TOP SIDE - RECEPTACLE ON BOTTOM"). The breakout has the
  modem's hole pattern as seen from its lettered side, and it works, so
  its receptacle must be on the lettered side. That is worked out, not
  seen: look at the breakout to confirm it.
- **Edge distance:** 2.55 mm (in effect 0.1") from the board edge to the
  centre of the J4 hole row nearest the edge, measured on the modem. The
  second row is then 3.82 mm from the edge. This sets the receptacle's
  overhang; holes farther in would let the board edge hit J22's shroud
  before the contacts engage.
- **Breakout board (Phase 0a/0b):** designed in `hardware/eos-breakout/`,
  generated by `gen_breakout.py`, and on order from OSH Park. 69.7 x
  31.9 mm, four layers, no vias: the original receptacle on the bottom
  edge fanned out to a labelled 2x25 0.1" header. The even-pin traces
  escape through the 2 mm strip between the pads and the board edge,
  spread over all four layers (0.16 mm traces, 0.20 mm gaps, more than
  15 mil from the edge), within OSH Park's 4-layer rules. Passes KiCad
  DRC. The 1:1 paper print has been checked against the modem's J4 holes
  and matches. Twelve of the even-pin traces run on the two inner
  layers, so when the boards arrive check continuity from every header
  pin to its slot pad before soldering the receptacle.
- For Phase 0b, short wires (under 10 cm) from the header to the 16550,
  in its PLCC-to-DIP adapter on a breadboard, are acceptable for a first
  test.
- Final: custom card PCB with the modem's outline, its three mounting
  points and its receptacle position: the 16550 and the glue logic above
  the receptacle, the ESP32 module at the jack end. Schematic and board:
  `hardware/card/` (see "Card board" in Phase 4).

---

## Phase 0a: Passive Bus Sniffing

**Goal:** Learn what the 486c actually does on the slot before driving anything.

Nothing connected to the slot may drive a signal in this phase.

1. Establish pin numbering and verify +5V and GND with a multimeter.
2. Add the board to the Enhanced slot in the EISA Configuration Utility
   (see "Configuring the slot" under Phase 0b).
3. Attach a logic analyzer (8 channels, 24 MHz is enough) to SLOT CS-,
   IOR-, IOW-, A0-A2, RST and pin 21.
4. In `DEBUG`, run `I 2F8`, `I 2F9`, `O 2F8 55`, and `I 3F8` as a control.
5. Capture a power-on or reset.

Questions to answer:

- Does SLOT CS- pulse low only for 2F8-2FF? (pre-decoded) Or never? (card must decode)
- Does pin 18 toggle as A0 between `I 2F8` and `I 2F9`?
- Is there a 1.8432 MHz clock on pin 21? What is its high level? XIN
  needs 3.5 V (see "Clock level on XIN"); a scope or the analyzer's
  threshold setting answers this, a multimeter on a running clock does not.
- Is RST active high?

### Tracing the original modem (no PC needed)

The modem's J4 pads are exposed, and its host-interface ASIC (U501,
Compaq 125905-003) sits right behind the connector. With a multimeter in
continuity mode, check which J4 pads reach U501:

- Pin 10 (SLOT CS-) connected, pins 37-43 (A3-A9) not -> the modem relies
  on the system's pre-decode, and so can this design.
- Pins 37-43 connected -> the modem decodes addresses itself; plan for
  the 74HCT688/GAL decoder.
- Pin 21 (COMMCLK) connected to anything -> the clock is expected to be there.
- Pin 49 (IOEN-): note whether it goes to the ASIC or is tied to a fixed level.
- Pin 14 (BUSRDY-): connected or not.

### Tracing results (2026-11-11)

Continuity checks on the original modem, from the J4 pads (and J1 for
pins 49/50) to U501. Pins 18-20 were used as a control and beeped, so
the pin numbering and the method are sound.

J4's pads carry solder bridges left from desoldering: pins 49 and 50
beeped together at J4 but not at J1, which was never desoldered. A
bridge can cause a false beep, not a false silence, so the "reaches
U501" results for pins 10 and 21 were rechecked at J1 and both hold.

| Slot pin | Result | Conclusion |
|----------|--------|------------|
| 10 (SLOT CS-) | Reaches U501 (one pin) | The modem uses the system's select |
| 18, 19, 20 (A0-A2) | Reach U501 | Register select, as expected |
| 37-43 (A3-A9) | No connection to U501 | The modem cannot decode its own address, so the 486c pre-decodes SLOT CS-. **Decoder not needed** |
| 21 (COMMCLK) | Reaches U501 | The modem took its clock from the slot. **Oscillator probably not needed**; confirm a clock is running on the machine |
| 49 (SLOT IOEN-) | No continuity to anything, and open circuit to ground and +5V in resistance mode, checked at J1 | The modem leaves IOEN- unconnected, so the 486c does not need it for a COM device. The card leaves it unconnected too |
| 14 (BUSRDY-) | No continuity to U501 (resistance to ground and +5V not measured) | The modem's bus chip never requested wait states, so it ran at the slot's normal bus timing. The card leaves pin 14 unconnected |

### Multimeter results on the 486c (2026-11-30)

Bare breakout in the slot, nothing else connected.

| Slot pin | Result | Conclusion |
|----------|--------|------------|
| 1, 26, 27 | Continuity to ground, power off | Ground pins and pin numbering confirmed |
| 15, 16 | Continuity to each other, power off; 5 V with power on | +5V pair confirmed |
| 17 (SLOT RST) | 0.16 V at a DOS prompt | Idles low, so active high. Wire straight to MR. The reset pulse itself has not been captured |
| 21 (COMMCLK) | 2.4 V DC average | A clock is running. **Oscillator not needed.** High level estimated at about 4.8 V (see "Clock level on XIN") |

The analyzer capture (steps 3 to 5 above) is no longer a prerequisite
for Phase 0b. The card connects to the slot exactly as the original
modem did, so a wrong assumption makes the UART fail to respond rather
than fight the bus, and the Phase 0b scratch-register test answers the
pre-decode question. Use the analyzer only if that test fails.

---

## Phase 0b: UART on the Bus (no ESP32)

**Goal:** The 486c sees a working COM port on the slot. No firmware involved.
On this machine the slot is COM1 (3F8, IRQ4); see "Configuring the slot".

Wire the 16550 and the IRQ gate; leave pin 49 (IOEN-) unconnected. Leave the serial side
unconnected except SOUT looped to SIN, CTS-/DSR-/DCD- tied low, and RI-
tied to +5V (inactive) so no input floats.

Tests:

1. `DEBUG`: `O 3FF 55` then `I 3FF` reads `55` (scratch register).
   Repeat with `AA`. `I 3FE` reads `B0`, which only the card's tie-offs
   produce.
2. BIOS lists the port (`DEBUG` `D 40:0 7` shows `F8 03 F8 02`).
3. A terminal program on COM1 echoes typed characters through the
   SOUT-SIN loop. This exercises interrupts.

Outcomes:

- Scratch register reads `FF` -> check IOEN- handling, then SLOT CS- and
  address wiring on the analyzer.
- Scratch works but no echo -> clock on XIN, or the IRQ path (OUT2- gate,
  EISA IRQ assignment).
- Hang or POST error -> bus contention; recheck CS2- and strobes.

### Configuring the slot

The 486c does not select the slot until a board is added to it in the
EISA Configuration Utility. With the breadboard fitted, the utility
reports "A board has been detected in the Enhanced Options Slot".

1. Step 2: highlight "Enhanced (Empty)", press INSERT, and choose
   `!CPQA010.CFG`, "Compaq Enhanced Option Slot Modem Board", from the
   System Configuration diskette. (`!CPQA000.CFG`, "Compaq Enhanced
   Option Slot Serial Board", is the untried alternative.)
2. Step 3: the utility assigns the board the COM port the integrated
   serial interface does not use. On this machine "Serial (A)" is COM2,
   so the board is COM1 (3F8, IRQ4). Swapping the two is possible and
   has not been tried.
3. Step 5: save.

Before this was done, every read at 2F8-2FF was answered by the
integrated serial port, which made the scratch-register test pass with
the card not selected at all. A read of the modem status register
(base + 6) tells the two apart: the card's tie-offs give `B0`, the
integrated port with nothing plugged in gives `00`.

### Results (2026-11-30)

Breadboard with the 16550 and the 74HCT125 on the breakout, slot
configured as above. `DEBUG` reads:

| Read | Result | Shows |
|------|--------|-------|
| `D 40:0 7` | `F8 03 F8 02` | BIOS lists COM1 and COM2 |
| `I 3FE` | `B0` | The card's tie-offs: the card is the one answering |
| `I 3FA` | `01` | Reset reached the chip |
| `I 3FD` | `60` | Transmitter empty |
| `I 3FF` after `O 3FF 55` and `O 80 00` | `55` | Scratch register holds a value |

Tests 1 and 2 pass. This confirms on the running machine that the 486c
pre-decodes SLOT CS-, that IOEN- and BUSRDY- can stay unconnected, and
that SLOT RST and the bus strobes work as wired.

Test 3 passes too: Telemate on COM1 (`COM1=3F8,12,4`, 9600 8N1, flow
control off) echoes typed characters through the SOUT-SIN loop. That
confirms COMMCLK on pin 21 drives XIN directly with no buffer, and that
the interrupt path through the 74HCT125 reaches IRQ4. **Phase 0b is
complete.**

The first attempt gave no echo because the BAUDOUT- to RCLK wire (DIP
15 to 9) was missing, so the receiver had no clock. From `DEBUG`, a
polled send (`O 3F8 41`, then `I 3FD`) showed `60`: sent, nothing
received. Note that a power cycle resets the line format to 5 bits, so
set the divisor and `O 3FB 03` again before any polled test.

---

## Phase 1: ESP32 Serial Link

**Goal:** Characters typed in a DOS terminal reach the ESP32 and echo back.

- Remove the loop; connect SOUT/SIN/RTS-/CTS- through the level shifter.
- Firmware: UART echo at a fixed rate (e.g. 9600 8N1), hardware flow control on.
- Then add baud tracking from BAUDOUT- and test at 2400, 19200, 57600, 115200.

### Test firmware

`firmware/phase1-echo/` is an Arduino sketch for the dev board (FQBN
`esp32:esp32:esp32doit-devkit-v1`, arduino-esp32 core 3.3.11). It
runs on the breadboard in the 486c (results below). It echoes at 9600 8N1
with RTS/CTS flow control, holds DCD- and RI- inactive, and toggles the
on-board LED on every byte received. Three keys in the DOS terminal run
the other checks, since USB must stay unplugged in the machine:

| Key | Action |
|-----|--------|
| Ctrl-R | Status report: UART rate, the rate measured on BAUDOUT-, DTR state, bytes received |
| Ctrl-B | Baud tracking on or off. Off at power-up |
| Ctrl-T | 1 kHz tone on GPIO25 for one second. Each press is one step louder: 1/8, 1/4, 1/2, full |

Flash it with the board out of the breadboard, or at least with the
Compaq off and the VIN wire removed:

```
arduino-cli compile --fqbn esp32:esp32:esp32doit-devkit-v1 firmware/phase1-echo
arduino-cli upload  --fqbn esp32:esp32:esp32doit-devkit-v1 -p /dev/ttyUSB0 firmware/phase1-echo
```

Test order, in Telemate on COM1:

1. 9600 8N1, flow control off: typed characters echo. If nothing
   echoes and the LED toggles, the ESP32 is receiving and is held off by
   RTS-; check that the terminal raises RTS, and the RTS-/CTS- wires.
   If the LED does not toggle, check SOUT through the level shifter.
2. Ctrl-R: the report should show BAUDOUT- at 153600 Hz = 9600 baud.
3. Turn RTS/CTS flow control on in Telemate and send a large text file;
   the echo should come back complete.
4. Ctrl-B, then change the terminal to 2400, 19200, 57600 and 115200.
   Echo should follow within about a quarter of a second at each rate.
5. Ctrl-T for the speaker path test below, once the R1/C1/C2 network is
   fitted.
- Run from slot power and check the 5V rail under WiFi load.
- Fit the external antenna (U.FL pigtail to RP-SMA) from this phase on,
  so WiFi range and TX power are tested as they will be used. Compare
  signal strength with the case closed.

### Results (2026-12-09)

Phase 1 wiring on the breadboard, test firmware flashed, 486DX-33
fitted. The 486c boots with the ESP32 on the serial side, and all five
tests pass as reported at the machine: echo at 9600, the Ctrl-R report,
a large ASCII upload with RTS/CTS on, baud tracking at the other rates,
and the speaker tone. The report text and byte counts were not written
down. **The serial link part of Phase 1 is complete.**

Not yet done, and carried into Phase 2: the 5V rail under WiFi load
(the test firmware does not turn WiFi on) and the external antenna.

A no-POST fault during this phase was a failed CPU, not the card: an
Am5x86-133ADZ that had been running straight from the 5 V socket. The
machine fails the same way with the slot empty, and starts with a
486DX-33 fitted. See `reports/Compaq 486c native CPU voltage.md`.

Speaker path test (settles whether pin 25 works on the 486c before the
card PCB is designed):

1. With the breakout in the slot and nothing connected to pin 25,
   measure its DC voltage and its resistance to ground (power off).
   Record both; the 10K figure is from the LTE Lite guide.
2. On the original modem, check continuity from J1 pad 25 to see where
   the modem's speaker signal came from. No connection would be a
   warning that the 486c does not use the pin.
3. Build the R1/C1/C2 network from "Speaker audio" and play a 1 kHz sine
   from DAC1 with a test sketch. Start at low amplitude.
4. Record: audible or not, the level at full scale, and whether the
   machine's volume control or any Setup option affects it.

A check that needs no ESP32: SOUT sending the letter `U` back to back is
a square wave at half the baud rate (600 Hz at 1200 baud). Feed SOUT
through 10K and the 1 uF capacitor into pin 25 and hold `U` down in a
terminal.

If pin 25 is silent on the 486c, the fallback is a small speaker or
piezo on the card driven from the same filter through a transistor.

#### Speaker path results (2026-12-09)

Ctrl-T in the test firmware, with GPIO25 wired straight to slot pin 25
(no capacitor, and the R1/C1/C2 network not yet fitted): the tone is audible through the
Compaq's speaker and its volume rises with each of the four levels.
**Pin 25 works as the speaker input on the 486c; the on-card speaker
fallback is not needed.** Still to record: the DC level and resistance
on pin 25 (steps 1 and 2), the lowest audible level, and whether the
machine's volume control affects it.

Quick win: flashing an existing ESP32 WiFi modem firmware such as Zimodem
at this point gives a working modem and validates the hardware, before
writing any custom AT code.

Zimodem is a hardware check only, not the final firmware. Its source
(commit a534e51, 2026-10-06) has no speaker output and no dial delay:
`DEFAULT_PIN_SND` is defined for each board and never used, `ATM` is
accepted and ignored, `ATL` is a different command (resend last packet),
and `ATD` answers as soon as the TCP connection opens. The dial sounds
and dial timing below are therefore part of the custom firmware. Adding
them to a Zimodem fork is the alternative; it would mean changing its
blocking dial code.

---

## Phase 2: WiFi Bridge

**Goal:** Data flows between the DOS terminal and a TCP socket.

- ESP32 connects to a configured WiFi AP (credentials set via AT commands,
  stored in NVS)
- `ATDT<host>:<port>` opens a TCP connection
- Data mode: bytes flow bidirectionally between UART and socket
- Honour RTS-/CTS- flow control in both directions
- `+++` with guard time returns to command mode

### Firmware

`firmware/wifimodem/` is the modem firmware (same board and core as the
Phase 1 sketch). It was flashed on 2026-12-09 and passes the tests
below on the 486c (see "Results"). Baud tracking and
RTS/CTS flow control are carried over from Phase 1 and are always on.

| Command | Action |
|---------|--------|
| `AT$SSID=name`, `AT$PASS=password` | Join a WiFi network. Saved in flash |
| `ATDT host:port` | Open a TCP connection; port 23 if omitted. Answers `CONNECT <rate>`, `NO CARRIER`, or `NO DIALTONE` when WiFi is down |
| `+++` | Back to command mode, with 1 s of silence before and after. The call stays up |
| `ATO`, `ATH` | Return to the call; hang up |
| `ATI` | WiFi state, IP address, signal, serial rate, call, and the reason for the last restart |
| `ATE0`, `ATE1` | Command echo |
| `AT&D0`, `AT&D2` | Ignore DTR; hang up when DTR drops (default) |
| `AT$OTA=password` | Allow firmware updates over WiFi. Off until a password is set |
| `AT$SCAN` | List the WiFi networks in range with signal strength |

Other standard commands (`ATZ`, `ATM`, `ATL`, `ATX`, `ATSn=v`, `AT&x`)
answer `OK` and do nothing yet, so terminal init strings work. DCD-
follows the call. The connection is raw TCP: a telnet server's option
negotiation shows as a few stray characters at connect (Phase 4).

WiFi transmit power was first set to 11 dBm to stay inside the slot's
350 mA, and later raised to the maximum (see "Results").
`ATI` reports "brownout" as the last restart if the 5V rail dipped far
enough to reset the ESP32, which is the Phase 1 power check that was
left open.

Once `AT$OTA=` is set and WiFi is up, later builds can be loaded with
the board in the machine and no USB:

```
arduino-cli compile --fqbn esp32:esp32:esp32doit-devkit-v1 firmware/wifimodem
arduino-cli upload  --fqbn esp32:esp32:esp32doit-devkit-v1 -p <modem IP> --protocol network --upload-field password=<password> firmware/wifimodem
```

Tests, in Telemate on COM1:

1. `AT` answers `OK`. `ATI` shows the serial rate Telemate is set to.
2. `AT$SSID=` and `AT$PASS=`, then `ATI` until it shows an IP address.
   The on-board LED lights when WiFi is connected.
3. `ATDT host:port` to a telnet BBS: `CONNECT`, then the BBS's screen.
4. `+++` gives `OK`; `ATO` returns to the call; `+++` then `ATH` ends it.
5. Download a file with ZMODEM at 115200 to exercise flow control.
6. `ATI` after all of that: "Last restart: power on" means no brownout.

### Results (2026-12-09)

All six tests pass as reported at the machine: the modem joins WiFi,
dials a TCP host, escapes with `+++`, returns with `ATO`, hangs up, and
runs from slot power with WiFi on. `ATI` reports a signal of -66 dBm
and "Last restart: power on", so WiFi at 11 dBm has not browned out
the 5V rail. The first attempt to join WiFi failed because the network
name was mistyped. **Phase 2 is complete.**

A later build adds `AT$SCAN`, a reason on `ATI`'s "not connected" line,
and the idle-low speaker pin. It was loaded over WiFi the same day, so
updating with the board in the machine works. The arduino-cli network
upload did not find the modem; the core's own tool did:

```
python3 ~/.arduino15/packages/esp32/hardware/esp32/3.3.11/tools/espota.py -i <modem IP> -p 3232 -a <password> -f <build path>/wifimodem.ino.bin
```

The link from the modem back to the network was weak with that build:
pings from the LAN took 100 to 470 ms with up to half lost, and updates
were rejected several times before one went through. Three changes
fixed it (2026-12-09): WiFi power saving off, transmit power raised
from 11 dBm to the maximum 19.5 dBm, and joining the strongest access
point where several share the network name (the default joined the
first one found, a weaker one on channel 1). Pings now take about
11 ms with none lost. `ATI` shows the channel. Whether the slot's 5V
rail holds at full power over a long session is still to be confirmed:
check `ATI` for a brownout restart.

Download test at full power: a 512 KB stream of numbered text lines
from a host on the LAN, dialled with `ATDT`, arrived in order and
complete, with no brownout restart and no buzz from the speaker
afterwards, as reported at the machine. A binary ZMODEM download has
not been tried.

The update tool often reports failure after the modem has in fact taken
the update and restarted, so check with `ATI` before sending it again.

---

## Phase 3: AT Command Set

**Goal:** Hayes-compatible command set for terminal software (Telix, Procomm, etc.)

Minimum commands:
- `AT` -> `OK`
- `ATZ` -> reset, `OK`
- `ATE0/ATE1` -> echo off/on
- `ATDThost:port` -> open TCP connection (`CONNECT <rate>`, `NO CARRIER`, `BUSY`)
- `ATH` -> hang up (close connection)
- `ATO` -> return to data mode
- `+++` -> escape to command mode
- WiFi setup commands (SSID/password)

Modem control lines:
- DCD- follows connection state
- DTR- drop hangs up

Incoming calls are out of scope (decided 2026-12-11): there is no
auto-answer and RI- stays inactive. `ATS0` is stored and has no effect,
and `ATA` answers `NO CARRIER`.

### Dialling sequence

A real modem takes several seconds between `ATD` and `CONNECT`, and DOS
dialling software expects that. The firmware reproduces the delay and
plays the matching sounds through the system speaker.

| Step | Sound | Duration | Register |
|------|-------|----------|----------|
| Off hook, wait for dial tone | Dial tone | 2 s | S6 |
| Dial | One DTMF pair per character of the dial string, at most 11 | 95 ms on, 95 ms off each | S11 |
| Comma in the dial string | Silence | 2 s | S8 |
| Ringing | Ringback, until the host name has been looked up | At least one ring | — |
| Answer | Recorded handshake | 8.8 s, the whole recording | S51 (seconds to play; 0 = all of it) |
| Connected | Speaker off, DCD- asserted, `CONNECT <rate>` sent | | |

- The host name is looked up in the background when `ATD` arrives. The
  TCP connection is opened half a second before the handshake sound
  ends, not earlier. A BBS starts talking the moment it is connected,
  and many give the terminal only a few seconds to answer their "do
  you do ANSI?" query (`ESC[6n`). The first version connected at `ATD`
  and played the handshake afterwards; 20forbeers.com:1337 (Mystic)
  then gave up on the terminal and showed no colour and wrong
  characters (2026-12-11).
- **The timing does not depend on the speaker.** `ATM0` silences the
  sounds and leaves every delay in place. `ATS50=1` skips the sequence
  and connects at once, for scripts that want speed.
- Failure: a host name that does not resolve returns `NO ANSWER` after
  the first ring; a connection that is refused or times out (S7
  seconds, default 50) returns `NO CARRIER` after the handshake sound,
  as a failed handshake would; WiFi not associated returns
  `NO DIALTONE` with no dial tone played. Because the connection is
  opened late, there is no busy tone. `BUSY` is returned only with
  `ATS50=1`, for a refused connection.
- The dialled "digits" are the first 11 characters of the host name:
  digits as themselves, letters as on a telephone keypad, a dot as `*`
  and a colon as `#`.
- The first ring always plays to its end.
- Any character from the PC during the sequence cancels the call with
  `NO CARRIER`, as on a Hayes modem. Terminal programs rely on this for
  their "abort dial" key.
- `ATM0` speaker off, `ATM1` on until connected (default), `ATM2` and
  `ATM3` accepted and treated as `ATM1`. `ATL0`-`ATL3` set the volume.
- `ATDP` (pulse dial) plays clicks instead of DTMF pairs.
- Nothing plays in data mode, so file transfers (ZMODEM and the rest)
  are unaffected.

### Firmware

`firmware/wifimodem/` now holds the Phase 3 firmware. Beyond Phase 2 it
adds:

| Command | Effect |
|---------|--------|
| `ATDT host:port` | Dial with the full sequence above |
| `ATDP host:port` | The same with pulse-dial clicks |
| `ATDL`, `A/` | Redial; repeat the last command line |
| `ATM0`, `ATM1` | Speaker off; on until connected |
| `ATL0`-`ATL3` | Volume: 1/8, 1/4, 1/2 (default), full |
| `ATQ`, `ATV`, `ATX` | Quiet; numeric result codes; `ATX0` gives a bare `CONNECT` |
| `ATSn=v`, `ATSn?` | S registers 0 to 63. In use: S2, S6, S7, S8, S11, S12, S50, S51 |
| `AT&W`, `ATZ`, `AT&F` | Save settings; reload them; factory settings |
| `AT&V` | Show settings |
| `ATS52=0` | Raw TCP. The default, `ATS52=1`, speaks Telnet |
| `AT$PB=5551212,host:port` | Phone book entry: dialling 555-1212 calls the host |
| `AT$PB=5551212,` | Remove the entry |
| `AT$PB?` | List the phone book |
| `AT$HELP` | List the commands |
| `ATI`, `ATI1`, `ATI2`, `ATI3` | Status (with firmware version, MAC address and uptime); settings; hardware; call times |
| `ATS53=1` | Print the call's length when it ends |
| `AT$SCAN`, `AT$JOIN=n,password` | List networks with numbers; join one by its number |
| `AT$PORT=n` | Port used when the dial string has none (saved; default 23) |
| `AT$REBOOT` | Restart the modem |
| `AT&Zn=host:port`, `ATDS=n` | Store a host in slot n (0 to 49); dial it |
| `AT&Z?`, `AT&Zn?` | List the slots and the phone book; show one slot |

The status pages, call timer, `AT$JOIN`, `AT$PORT` and `AT$REBOOT`
(added 2026-12-11, firmware 0.4.0) follow the WiModem232 Pro's `ATI`
pages and `AT*` commands. Firmware 0.5.0 adds the stored slots, which
are standard Hayes and are also what the WiModem232 Pro uses: the
user's DOS software sends `AT&Z?` as its modem init string, which 0.4.0
answered with `ERROR`. With 0.5.0 on the modem the user reported that
everything works (2026-12-11), with no detail on individual commands.

Phone book (added 2026-12-11): a dial string made only of digits,
dashes, brackets, spaces and commas is looked up by its digits, so a
DOS dialling directory can hold telephone numbers. A number that is
not listed is dialled as typed and ends in `NO ANSWER`. The dial tones
are those of the number typed. The book is one string in flash, up to
3,500 bytes. Compiled; not yet run on the modem.

Telnet (added 2026-12-11, after a BBS showed stray characters and no
colour): the modem answers the far end's option commands itself and
passes only data to the PC. It reports the terminal type `ANSI` and a
screen of 80 by 24, agrees to binary mode in both directions, lets the
far end echo, and doubles any byte 255 the PC sends. Checked on Linux
against a sample negotiation, including one split across two reads;
not yet run on the modem.

Settings changed by commands last until power-off unless saved with
`AT&W`. The WiFi name, password and update password are saved at once,
as before.

Checked off the hardware (2026-12-11): the firmware compiles
(1,063,115 bytes, 81% of the program space), and the sound generator,
built for Linux with the DAC and FreeRTOS calls replaced by stand-ins,
produces the right output: dial tone at 350 and 440 Hz only, the tone
pair for "5" at 770 and 1336 Hz only, silence at exactly mid-scale,
the recording reproduced to within one step, and the ramps at each end.
The dial state machine, the result codes and the saved settings have
not been run anywhere yet.

Results on the 486c (2026-12-11): the first build's dial sequence and
sounds were reported as working, with no detail on individual tests.
With the late connection and Telnet, 20forbeers.com:1337 shows its
colours and characters correctly. Not reported back: the phone book,
`AT$HELP`, saved settings, and tests 5 to 10 below. One open report:
dialling a host worked only with a space after `ATDT`; no cause was
found in the code and it has not been retested.

Tests on the 486c:

1. `ATI` reports "phase 3" and the speaker setting.
2. `ATDT` to a working host: dial tone (2 s), tones, one ring, the
   handshake, then `CONNECT`. About 16 s in all. No sound after
   `CONNECT`, and no buzz when idle afterwards.
3. `ATM0`, dial again: silent, same delay.
4. Press a key during the sequence: sound stops, `NO CARRIER`.
5. Dial a port nothing listens on: full sequence, then `NO CARRIER`.
6. Dial a name that does not exist: `NO ANSWER`.
7. `ATL0` to `ATL3`: volume steps. Note the setting that suits.
8. `ATS50=1`: connects at once, no sound.
9. `ATL1&W`, power cycle, `AT&V`: the setting survived.
10. Dial from Telix's or Procomm's dialling directory, including its
    abort key and redial.

---

## Phase 4: Polish

- Final card PCB in the original modem's form factor, with the shield mounting.
  First layout 2026-12-21, on measurements from photos (see "Card board" below)
- A printed piece for the lamp's half of the phone-jack opening (the
  antenna fills the other half), clear of the sliding door (see "Rear
  panel: antenna and status display")
- OLED status display in the case's side plastic: I2C driver, status
  screen, and firmware that tolerates the display being absent or
  unplugged while running.
  Works on the breadboard in the 486c (firmware 0.6.0, 2026-12-14; see
  "Status display" below)
- Speaker audio network (R1, C1, C2) on the card PCB, with the values
  settled on the breadboard

### Card schematic

`hardware/card/wifimodem-card.pdf` (first version 2026-12-14, not built).
It is the breadboard circuit, with these changes:

- The ESP32 is a bare ESP32-WROOM-32UE module soldered to the card, not
  a dev board (decided 2026-12-14). That adds a 3.3 V regulator
  (LD1117V33, TO-220, fed from the slot's 5V as the dev board's
  regulator is now), a reset button, a boot button, and a 6-pin header
  for flashing on the bench. The card has no USB, so the rule about
  never connecting USB while slot-powered becomes: fit the bench power
  jumper only with the card out of the machine. A USB connector for
  flashing was considered again on 2026-12-21 and left off: there is
  room for one, but it could not be reached with the card in the
  machine, it needs a surface-mount bridge chip, it brings back the
  5 V back-feed hazard, and updates over WiFi and the header J3 (pins
  in the order of an ESP-Prog's program header) already cover it.
- Six 10K pull-ups to 3.3V (one SIP network) hold SIN, CTS-, DCD- and
  RI- inactive while the ESP32 is in reset, and pull up EN and GPIO0.
- A status lamp, D1: an RGB lamp at the rear end on GPIO2, GPIO32 and
  GPIO33 (2026-12-22; the first version had a single LED on GPIO2,
  which the firmware already lights while WiFi is connected). See "Rear
  panel: antenna and status display".
- An antenna jack, J4, and a U.FL socket, J5, joined by the net ANT
  (2026-12-22). J4 is the plain right-angle kind, not the long bulkhead
  kind.
- Every part except the module is through-hole, for easy soldering: the
  16550 in a PLCC-44 socket, the 74HCT125 and 74LVC245A in DIP.

- The display header J2 has the OLED module's pin order (1 GND, 2 3.3V,
  3 SCL, 4 SDA), and the display lines have no clamp diodes (changed
  2026-12-14, when the display moved inside the case; the first version
  had 3.3V, SDA, SCL, GND and a 1N4148 from each line to each rail).

The regulator, the pull-ups, the buttons and the flashing header are
proposals and are not tested.

### Card board

`hardware/card/wifimodem-card.kicad_pcb` (first version 2026-12-21;
antenna jack and status lamp added 2026-12-22 and set back onto the
card the same day; on 2026-12-23 moved to the caliper figure, the
antenna jack put exactly on its centre line, the cut-out under it taken
out again, and the silkscreen reduced to labels with the author's
line; not ordered, not built),
made by `gen_board.py` from the schematic's netlist. Pictures:
`wifimodem-card-top.png` and `-bottom.png`.

- **Outline:** the modem's, 88.0 x 64.6 mm, with its three mounting
  points and the receptacle where the modem's J4 is. All of that was
  measured from photos of the modem beside a ruler and is good to about
  0.5 mm (table in the slot reference file, "Board dimensions"). The
  user printed `wifimodem-card-1to1.pdf` at full size, measured it
  against the modem and found it good (reported 2026-12-22). That print
  did not show the two things added since, the antenna jack and the
  lamp, which are where the modem's two telephone jacks were. Where
  those jacks are along the rear edge is from two rear views and the
  user's calipers (see "Rear panel: antenna and status display"): the
  user checked a second print against the modem on 2026-12-23, found
  the jacks' mating-side end right and the antenna jack a little too
  near the far edge, and gave the jacks' width, 25 mm. The print draws
  the line of the jacks' faces with its two ends and the wall between
  the jacks, the line of the machine's back 5 mm beyond, and both
  centre lines. How far the jacks' faces are past the rear edge is
  still from photos alone. The figures are the constants under MEASURED
  in `gen_board.py`.
- **No cut-out:** the rear edge is straight, as the modem's is. Under
  the antenna jack's barrel, 6.7 mm in from the rear edge and 21.4 to
  33.9 mm from the far edge, the card has no tracks and no parts, so
  that a cut-out can be filed if the antenna's knuckle touches the
  card (see "Rear panel: antenna and status display").
- **Silkscreen:** labels only, no instructions (the user, 2026-12-23):
  the card's name, revision and date, part references, pin names and
  the slot's end pin numbers. "J1 BODY ON THIS SIDE" and the solder
  side's two lines ("faces the shield", "all parts on the other side")
  are gone; the receptacle's outline on the component side still shows
  where its body goes. The author's line, "(C) 2026 Jeff Mills" as in
  the firmware, is under the name on both sides. The firmware's ASCII
  signature was on the solder side for a few hours on 2026-12-23
  (50 x 7.5 mm along the far edge; the component side has no room for
  it); the user had it taken off again.
- **Sides:** every part is on the top side, the receptacle's body too,
  as on the modem. In the machine the top side faces the outer wall and
  the solder side faces the shield and the card cage.
- **Placement:** the 16550's socket above the receptacle, where the
  modem has its own PLCC socket; the 74HCT125 above it and the 74LVC245A
  to its right; the module in the middle with its antenna connector
  toward the rear; behind it at the rear end the antenna jack J4 in
  the place of the telephone jack nearer the far edge (centre line
  27.65 mm from the far edge, 36.95 mm from the mating edge), the U.FL
  socket J5 beside it toward the far edge, and the lamp D1 in the
  place of the other jack (centre line 40.5 mm from the far edge,
  24.1 mm from the mating edge), with its resistor R9 between the two
  and R10 and R11 toward the mating edge; the display's two series
  resistors left of the module and its two pull-ups under the lamp;
  the regulator
  lying flat above the module on a 3.3 V
  copper area (its tab is the 3.3 V output, so a screw and nut through
  the tab are at 3.3 V: the solder side keeps ground copper away from
  the hole); the display header J2 at the middle of the far edge, a
  right-angle header whose plug lies flat over the board; the buttons,
  the flashing header and the bench power jumper at the lower right.
- **Mounting points:** 3.2 mm plated holes in 5.6 mm ground pads. The
  thread of the modem's screws and standoffs is not known; 3.2 mm clears
  M2.5, 4-40 and M3. This is not what the modem has (the user,
  2026-12-23): on the modem each of the three points carries a round
  standoff with an inside thread, set through the board from the solder
  side and soldered into a square tinned pad, and the shield is screwed
  to the two on the far edge. From the top-view photos the pads are
  about 6.6 mm square and the standoff's end in the board about 4.4 mm
  across, so the modem's standoffs do not go into a 3.2 mm hole. The
  user chose loose hardware over soldered standoffs, to keep the card
  simple (2026-12-23), so the card stays as drawn: at each of the two
  far-edge points a metal threaded standoff of the modem standoff's
  height between the card and the shield, held by a screw from the
  component side, with the shield screwed to its other end. The pads
  are bare ground copper on both sides, so a metal standoff grounds the
  shield as the modem's do. Heads, nuts and washers should be no more
  than about 6 mm across: R11's pad is 4 mm from H3's centre.
- **Tracks:** two layers, found by the router in `gen_board.py`: 0.24 mm
  tracks (0.5 mm for 5V, 3.3V and ground), 0.2 mm clearance, 0.6 mm vias
  with 0.3 mm holes, ground poured on both sides. The even slot pins
  the card uses (2, 4, 6, 8, 10, 12, 18 and 20) leave through the strip
  between the pads and the mating edge, as on the breakout, at 0.2 mm
  width. The antenna track is drawn by rule, not by the router: from
  J4's pin on the solder side, because the jack's metal body lies on
  the component side there, through one larger via to J5's pad.
- **The 16550's socket:** KiCad's footprint for a through-hole PLCC-44
  socket, with its 44 holes widened from 0.8 to 1.0 mm (2026-12-23):
  the drawing of the socket to buy, Amphenol FCI's 54020-44030LF, asks
  for 1.00 +0.10 -0.00 mm. The pads are KiCad's 1.42 mm, which leaves a
  ring of 0.21 mm round each hole. Nothing else on the board changed
  with it: tracks, pads and places were compared with the board before.
- **Checks (2026-12-22):** KiCad's rule check finds nothing, no pad is
  left unconnected, and the board's nets match the schematic's. The
  schematic in turn matches the breadboard wiring (`check_netlist.py`).
  These checks say nothing about fit in the machine.

Not known, and to settle before ordering:

- Whether the jack and the lamp meet the rear opening in height. The
  opening is 14 mm high and 25 mm wide, and the antenna jack is in the
  middle of its half of that width. Its barrel's centre line is 6.4 mm
  over the card (its drawing); where the opening's lower edge is
  against the card's top side is not measured, and neither is the
  antenna knuckle's diameter (see "Rear panel: antenna and status
  display"). How far the telephone jacks' faces are past the rear edge
  is from photos.
- The room over the top side. The tallest parts are the two
  electrolytics (C6 about 13 mm, C7 about 11 mm), the PLCC socket
  (8.15 mm, its drawing) and J2 with its plug. The modem's own PLCC socket is at the same place;
  its jack block, about 12 to 13 mm high, was the tallest thing on it
  (the antenna jack is 9.9 mm high).
  Lay C6 and C7 on their sides if the wall is closer than that.
- The room under the solder side: the shield is about 5 mm away (from
  the photos), so trim the leads and keep a screw through the
  regulator's tab short, or leave it out. The antenna jack's legs come
  2.3 mm out of a 1.6 mm card untrimmed.
- C6's size. Its footprint is for a 10 mm can with leads 5 mm apart,
  which is what distributors list for Vishay's 470 uF 25 V radial
  capacitors; the one on hand (MAL219056471E3) was not found in a list
  and has not been measured.
- Whether the shield's standoffs want ground. The two pads on the far
  edge join the shield to the card's ground, as the mounting pads of the
  modem appear to.
- The loose standoffs for the shield (see "Mounting points" above).
  Needed with calipers: the modem standoff's height from the board to
  the shield, because the shield's tab has to meet the screw post on
  the I/O board; and the thread of the shield's screws, if they are to
  be used again (M2.5 hardware otherwise, which should pass the
  shield's holes, going by the photos). What goes into the modem's
  third standoff, by the mating edge, is not known; it is empty in the
  photos, and the card's third hole stays empty unless something in
  the machine screws into it.
- The modem's edges have three pairs of shallow bites, about 1.4 mm
  deep: far edge about 8 to 17 mm and 60 to 71 mm from the J1 end,
  mating edge about 42 to 53 mm. They look like the break-off points of
  the maker's panel and are not copied. If the shield or the machine
  turns out to reach into one of them, file the card to match: only
  ground copper is near those edges.

The files for a board maker are not in the repository. Make them, once
the points above are settled, with `/usr/bin/python3 gen_board.py --fab`
(Gerber and drill files in `fab/` and `wifimodem-card-gerbers.zip`).

### Status display

Firmware 0.6.0 (2026-12-14) drives the display, and it works on the
breadboard in the 486c: see the results at the end of this section.

The module on hand is a 0.96" 128x64 board with a 4-pin header marked
GND, VCC, SCL, SDA (left to right from the screen side, header at the
top). Its address jumper is at 0x78, which is 0x3C as the firmware
counts it. It carries a 3.3 V regulator (marked 662K) and 4.7K
resistors, taken to be its I2C pull-ups. The controller was taken to be
an SSD1306, as on other boards of this pattern, and the module works
with the firmware written for one; the number on the flex cable,
3325301101, was not found anywhere. The panel is plain blue (reported
2026-12-14).

Breadboard wiring, four wires and no other parts (also on the wiring
page, `hardware/breadboard/breadboard-wiring.html`):

| Module pin | Goes to |
|------------|---------|
| GND | GND rail |
| VCC | 3.3 V rail (the ESP32 board's 3V3), not +5V |
| SCL | ESP32 GPIO22 (D22) |
| SDA | ESP32 GPIO21 (D21) |

What it shows:

| Modem state | Word | Top line | Above the word |
|-------------|------|----------|----------------|
| No network name saved | No WiFi | Last command, left | |
| Network not joined | Looking for router | Last command, left | |
| Idle | Ready | Last command, left | |
| Dial tone and digits | Dialing... | Host and port, centred | |
| Ringing | Ringing... | Host and port, centred | |
| Handshake, or dialling with `ATS50=1` | Connecting... | Host and port, centred | |
| Call up, in data mode or after `+++` | Connected | Host and port, centred | Call length, `00:04`, then `1:23:45` |
| Update over WiFi being received | Updating | | |

An address too long for the top line moves along it like a ticker
(firmware 0.12.0, 2026-12-14, asked for by the user). Before that it
was cut short with "...". It stands still for 2 seconds with its start
at the left edge, then moves left 1 pixel every 0.05 s (2 pixels every
0.1 s in 0.12.0), followed after
a gap of 24 pixels by its own start coming round, and stands still
again when it is back where it began. An address that fits is centred
and still, as before. The top line holds about 20 characters, so
`20forbeers.com:1337` fits and an address of 38 characters takes 13.7 s
for one round. The ticker runs through dialling and the call, starting
from its beginning when the address changes. The last command, at the
top left between calls, is still cut with "..." and does not move.

- `tickerOffset()` in `screen.h` gives the position from the time since
  the address appeared, and the constants beside it (`TICKER_HOLD_MS`,
  `TICKER_STEP_MS`, `TICKER_STEP_PX`, `TICKER_GAP`) set the pace.
  `updateDisplay()` keeps the time, as a count of the pictures it has
  made (since 0.12.1), so the address moves one step with each picture
  however late the main loop comes round.
- Each step sends the display 256 bytes, the top 16 rows, 20 times a
  second. See "Tearing" below for how long that takes.
- The address on the display can now be 63 characters long (it was 47).

Tearing (reported by the user on 0.12.0, 2026-12-14: "tearing really
bad"; changed in 0.12.1, after which the user reported "the scrolling
works", and with 0.12.2 "it works now"). The display draws its picture afresh about every 11 ms (worked
out from the controller's settings, not measured), and over I2C it
cannot be asked where it has got to, so a change is seen half made if
it takes long to send. In 0.12.0 a ticker step took about 26 ms: 283
bytes on the bus at 100 kHz, the upper 8 rows first and the lower 8
rows 13 ms later. So at every step the upper half of the letters stood
2 pixels to the left of the lower half for a whole picture or more.
0.12.1 changes three things:

- The bus runs at 400 kHz (`I2C_HZ` in `display.h`), the most the
  SSD1306's datasheet allows. A step is now 269 bytes and about 6 ms.
- Pages that changed next to each other are sent in one transfer, a
  column at a time (`sendBand()`, using the controller's vertical
  addressing mode), when that takes no more bytes than sending them
  apart. The two halves of a column then arrive 23 microseconds apart,
  so a letter no longer shears across its middle; what can still be
  caught is one picture with a slanted seam, the address 1 pixel
  further on to the left of it than to the right.
- The ticker moves 1 pixel 20 times a second, not 2 pixels 10 times,
  so the seam is 1 pixel.

0.12.1 had a fault of its own (reported by the user with a photo,
2026-12-14: "the scrolling works, but there are random redraws and
misplaced chars all over"). The photo shows the lower half of the SSID
drawn again under the top line and beside the word, and the counter
without its upper half, while the ticker line and the counter's last
digit, both sent as bands, are right. 0.12.1 sent changes as bands
(vertical addressing mode, with a window of pages and columns) but
still sent the whole picture every 5 s a page at a time (page
addressing mode). The likely cause, not proven: after a band the
controller keeps the band's window, and puts pages sent the other way
inside it. The datasheet says the window commands are for the
horizontal and vertical modes only and does not say what page mode
does after them. 0.12.2 sends the whole picture as one band too, so
there is one way of sending, and every transfer sets its own window.
The user reported that it works (2026-12-14), which fits that cause.
`sendColumns()` (page mode) is left only for a display that cannot
take bands (`BLOCK_WRITES` false), where it is never mixed.

If it still shows: the bus can go faster than the datasheet allows
(other firmware runs these modules at 700 kHz), or the ticker can be
slowed. Tear-free for certain would need the controller's frame signal,
which these modules do not bring out. An SH1106 has no vertical
addressing mode: for one, set `BLOCK_WRITES` to false in `display.h`.

A dial command is never the "last command" on the display (since
0.11.2, 2026-12-14). While its call lasts the top line gives the host,
and when the call or the attempt is over the top left is empty until
the next command. Before that fix, a call that ended without a command
(the far end hanging up, or DTR dropping) left `ATDT` and the address
at the top left, which the user reported as the address staying up
after a disconnect. `A/` still repeats a dial command; only the display
forgets it.

The top line, the call length and the "..." after the words were added
in firmware 0.7.0
(2026-12-14), from a video of a WiModem232 Pro making a call
(youtube.com/shorts/DSH5tzADCDs, 39 to 48 s). It shows the last command
(`ATZ`) small at the top left with the middle empty, then "Dialing..."
with the host and port centred at the top, then "Connected", and from
one second into the call a `00:01` counter between the host and the
word. With the photo of "Ready", those are the WiModem screens seen so
far. Differences kept on purpose: this display keeps its word in the
middle while a command is shown, and has "Ringing..." and
"Connecting..." for the parts of the dial sequence the WiModem does not
have. "Looking for router" is from a forum post about an older
WiModem232; "No WiFi" and "Updating" are this firmware's own. The last
command is shown with its password hidden (`AT$PASS=***`, `AT$OTA=***`,
`AT$JOIN=3,***`), because the display can be read from outside the
case. During a
call the picture changes once a second, for the counter.

Modem lights on the screen were tried and taken out again (2026-12-14).
Firmware 0.8.0 drew a row of seven dots between the word and the bottom
line, for the lights on the front of a Hayes modem, solid when lit and
a ring when dark, with `ATS54=1` to leave them out. On the real display
the user found the screen too crowded, and 0.9.0 has no lights and no
S54; the screen is the 0.7.0 one again. Three lighter versions were
drawn as pictures (3-pixel dots, 5-pixel dots, a thin bar in seven
pieces) and none was taken up. The lights and what lit them, in case
they come back in some form:

| Light | Lit when |
|-------|----------|
| HS, high speed | The serial speed is 9600 or more |
| CD, carrier detect | A call is connected |
| OH, off hook | From the start of dialling until the call ends |
| RD, receive data | Bytes are going to the PC (held 80 ms) |
| SD, send data | Bytes are coming from the PC (held 80 ms) |
| TR, terminal ready | The PC holds DTR on |
| MR, modem ready | The WiFi network is joined |

A Hayes modem's AA (auto answer) was left out, because nothing ever
calls this modem; HS had its place.

Real LEDs beside the screen, as the WiModem has, were considered the
same day and set aside for now: seven small red ones and a bright RGB
one for WiFi. They would not need more wires. An I2C port expander (an
MCP23017 comes in DIP-28 and runs on 3.3V) on a small board with the
LEDs and the display shares the display's two data wires, so the cable
stays at four. Driving ten LED channels straight from the ESP32 would
take ten more wires, and the card has nine spare outputs. To check
first if this is taken up: whether the RGB LED's blue and green are
bright enough from 3.3V, and the extra current against the slot's 350
mA.

One RGB lamp did go on the card on 2026-12-22, at the rear end and not
beside the screen: see "Rear panel: antenna and status display". The
question about blue and green from 3.3V applies to it.

Display settings (firmware 0.10.0, 2026-12-14), each saved in flash as
soon as it is given, like `AT$PORT`:

| Command | What it does |
|---------|--------------|
| `AT$BRIGHT=n` | Brightness: 0 turns the display off, 1 is dim, 2 medium, 3 full. 3 is the default and is how the display was before |
| `AT$FLIP=1` | Turns the picture upside down, so the module can be mounted either way up. `AT$FLIP=0` is the default |
| `AT$DIM=n` | After n minutes (up to 999) with nothing typed and no call, the display drops to brightness 1; the next key brings it back. 0, the default, never dims |

`AT$BRIGHT?`, `AT$FLIP?` and `AT$DIM?` print the value, and `ATI2`
shows all three. Dialling, a call and an update count as use, so the
display never dims during them. `AT$DIM` is there because the pixels of
an OLED fade with use, and "Ready", the network's name and the speed
sit in the same place for as long as the machine is on. A display set
to brightness 0 or 1 is left as it is. The three brightness levels set
the controller's contrast together with its pre-charge period and its
VCOMH level, because contrast alone changes little; the values for 1
and 2 (the table `LEVELS` in `display.h`) were chosen from the
datasheet and other drivers and have not been judged by eye. Inverted
colours were offered and turned down.

`ATI` also gives a copyright line since 0.10.0 ("Copyright (C) 2026
Jeff Mills"), and since 0.11.1 (2026-12-14) it opens with the user's
"k0bura" signature, the five lines of ASCII art from the foot of the
about page of sych0.net. With it `ATI` is 19 lines and still fits one
screen. The portrait above it on that page was considered and left
out: at 55 lines by 80 columns it is more than two screens, and cut to
half size the face is lost.

Start-up screen (firmware 0.11.0, 2026-12-14): for the first 3 seconds
after every start the display shows a logo in place of the status, as
the WiModem shows one. The user chose it from nine designs drawn as
pictures: five plain ones, then four in the style of sych0net, the
user's BBS-themed site, of which this is the first. It is the site's
banner cut down to 128 by 64: "SYCH0NET" in block letters with a
half-lit shadow, a rule that fades out at both ends, "WiFi MODEM", and
the site's tagline, "where the phosphors never fade", in letters 5
pixels high. Under it the firmware writes its version at the left
("v0.11.0") and "(C) 2026 Jeff Mills" at the right. The site is amber;
this panel is blue.

- The logo is a picture of the top 56 rows, `bootlogo.h`, made by
  `firmware/tools/logo2header.py`, which draws it; change the logo
  there and run it again. The bottom line is drawn by the firmware
  (`renderBoot()` in `screen.h`) in a fourth font, 8-pixel Helvetica
  (`font_fine`), so the logo does not change with the version.
- The status behind it is worked out as usual, so "Looking for router"
  or "Ready" appears the moment the 3 seconds are up. An update that
  starts within them shows "Updating" at once.
- A restart of any kind shows the logo, so it is also a sign that the
  modem did restart: after an update, or `AT$REBOOT`.

Firmware 0.7.0 compiles (1,104,827 bytes, 84%), its screens were looked
at as preview pictures, the simulated-display test passes with it, and
the password hiding was tested on Linux against twelve command lines.
It was loaded onto the modem over WiFi the same day; see the results
below.
The word is drawn in the largest of three sizes that fits; a name too
long for its place ends in "...". The top line stays inside the first
16 rows and the word below them, so on a yellow-over-blue panel nothing
crosses the colour boundary.

How it is built:

- `screen.h` draws the picture and touches no hardware, so
  `firmware/tools/screen_preview.cpp` draws the same screens to picture
  files on a PC, the start-up screen among them.
- `display.h` sends the picture. The display has its own task; the main
  loop only hands it the newest status, 20 times a second at most (10
  before 0.12.1), and never waits for it. Every 5 s the task sets the display up and sends
  the whole picture, which is what brings a display back after it is
  plugged in late or unplugged and replugged, and takes about 25 ms at
  400 kHz (0.1 s at 100 kHz, before 0.12.1). In between it sends only
  the columns that changed (since 0.8.0, written for the lights and
  kept): a tick of the call counter is about ten bytes. Before 0.8.0 every change sent the whole picture.
- The fonts are the X11 Helvetica Bold bitmaps at 18, 14 and 10 pixels,
  and Helvetica at 8 for the start-up screen's bottom line, turned into
  `oledfont.h` by `firmware/tools/font2header.py`. Their licence is
  carried in that header.
- `display.h` has one setting for a different module: `COLUMN_OFFSET`
  is 2 for an SH1106 controller (most 1.3" modules). Which way up the
  picture is was a setting there too, and is the command `AT$FLIP`
  since 0.10.0.
- `ATI2` reports whether the display answered.

Checked off the hardware (2026-12-14): the firmware compiles (1,103,999
bytes, 84% of the program space). The preview pictures of all the
screens were looked at, and the "Ready" screen compared with the
WiModem photo. `display.h`, built for Linux against a stand-in for the
I2C bus and an SSD1306, delivers the whole picture to the right place
and turns the display on only afterwards; it reports a display that is
unplugged, or that stops answering part-way through a picture, and
restores the picture after a replug with no new status, including a
replug between two refreshes that the modem never saw. Not checked:
anything that depends on the real controller, such as which way up the
picture is.

Checked off the hardware for 0.9.0 (2026-12-14): the firmware compiles
(1,105,527 bytes, 84%). `screen.h` is the 0.7.0 file again, byte for
byte. The simulated-display test, extended for the new way of sending,
passes: a tick of the counter sends ten bytes with no new setup, an
unchanged status sends nothing, the whole picture goes out again after
5 s, and a display that is replugged, or stops answering part-way
through a small change, gets everything afresh. The password hiding
still passes its twelve cases.

Checked off the hardware for 0.10.0 (2026-12-14): the firmware compiles
(1,107,115 bytes, 84%). The simulated-display test passes with the new
cases: each brightness level sets the display up afresh with its three
values, brightness 0 turns the display off and sends nothing more even
when the status changes, coming back on sends the picture as it then
is, and a flip sends the other two direction commands and the whole
picture. The rule for dimming and the reading of the commands' numbers
were tested on Linux as copies of the firmware's functions. `AT$HELP`
is still 21 lines, which fills a 25-line screen.

Checked off the hardware for 0.11.0 (2026-12-14): the firmware compiles
(1,109,523 bytes, 84%). The start-up screen as the firmware draws it is
the chosen design pixel for pixel, and the status screens are unchanged
from 0.9.0. The simulated-display test passes with the start-up screen
shown, the status changing behind it, and the change to the status.

Checked off the hardware for 0.12.0 (2026-12-14): the firmware compiles
(1,110,023 bytes, 84%). A test of the ticker on Linux draws every step
of two rounds: each picture is the one before it moved 2 pixels to the
left, only the top 16 rows ever change, the picture at the end of a
round is the one it began with, and an address that fits is drawn as in
0.11.2. The other eleven status screens are unchanged from 0.11.2, and
the simulated-display test passes with a ticker step added (256 bytes
in 11 transfers, with no new setup).

Checked off the hardware for 0.12.1 (2026-12-14): the firmware compiles
(1,110,591 bytes, 84%). The simulated display was taught the vertical
addressing mode, and the same tests pass: a ticker step is 256 picture
bytes in 3 transfers (0.12.0: 11), a tick of the call's counter 12
bytes in 3, the whole picture 19 transfers of at most 129 bytes, and
no byte is dropped for want of room in the I2C buffer, which is now 257
bytes. The ticker test passes with 1-pixel steps.

Checked off the hardware for 0.12.2 (2026-12-14): the firmware compiles
(1,110,391 bytes, 84%). The simulated display now counts as an error
any picture byte sent a page at a time after a band: with 0.12.1's
refresh put back the test fails, with 0.12.2 it passes. The whole
picture is now 8 transfers of at most 257 bytes.

Tests on the modem:

1. Power on with the display wired: "Looking for router", then "Ready",
   with the SSID at the bottom left and the baud rate at the bottom
   right. The picture is the right way up and not mirrored. Note the
   panel's colours.
2. `ATI2` ends with "Display: connected".
3. Change the terminal's speed: the bottom right follows.
4. Dial a host: "Dialing...", "Ringing...", "Connecting...", then
   "Connected" with the call's length counting up, and the host at the
   top throughout. `ATH`: back to "Ready", with `ATH` at the top left.
   When the far end ends the call instead, or the dial fails: "Ready"
   with nothing at the top.
5. Pull the display's VCC wire during a call and put it back: the
   picture returns within 5 s and the call is not disturbed.
6. Power on without the display: the modem works as before, and `ATI2`
   says "Display: not found".
7. A ZMODEM transfer with the display attached: no errors and the usual
   speed, with the call's counter changing the picture every second.
8. `AT$PASS=` with the real password: the top left shows `AT$PASS=***`.
9. `ATI2` ends with "Starts:", the number of times the firmware has
   started and the last six reasons, newest first.
10. `AT$BRIGHT=1`, `2`, `3`: three levels that can be told apart, with
    no flicker or uneven rows at the low ones. `AT$BRIGHT=0`: dark;
    `AT$BRIGHT=3` brings the picture back. Power cycle: the level is
    kept.
11. `AT$FLIP=1`: the picture is upside down and not mirrored.
    `AT$FLIP=0` puts it back.
12. `AT$DIM=1`, then leave the keyboard alone: after a minute the
    display dims; a key brings it back at once. During a call longer
    than a minute it does not dim. `AT$DIM=0` afterwards.
13. `ATI` shows the copyright line, and `ATI2` the display's settings.
14. `AT$REBOOT`, or power on: the logo for about 3 seconds, with the
    version at the bottom left and the copyright line at the bottom
    right, then the status. Whether the shadows and the tagline can be
    made out on the real panel.
15. `ATI` opens with the signature, its lines lined up as on the site,
    and the whole page fits the screen without scrolling.
16. Dial a host whose address is longer than about 20 characters: the
    top line stands still for 2 seconds, then moves left and comes
    round. It can be read while it moves, with no tearing between its
    upper and lower half. A short address is centred and still.
17. A file transfer during a call to such a host: the usual speed, with
    the ticker running.
18. Since 0.12.1 the display's bus runs four times as fast. The display
    still shows every screen whole, with no stray dots, and "display
    lost" does not appear on the ESP32's USB serial port.
19. Dial a host with a long address with the speaker on: no ticking in
    the speaker from the display being sent 20 times a second.

Results on the modem (2026-12-14): firmware 0.6.0 was loaded over WiFi
with the display wired to the breadboard as above (the update tool
succeeded at the first attempt; the modem answers to
`compaq-modem.local`, so its IP address need not be looked up). The
display was reported as working and showing "Ready", all in blue. Not
reported: the corners, and tests 2 to 8.

The picture is coarser than the WiModem232 Pro's, as seen side by side
(2026-12-14). The WiModem's screen is a different kind: its maker
describes it as a full colour 160x80 TFT (cbmstuff forum, 2023-11-17),
which has more pixels and shades the edges of its letters, where this
OLED has 128x64 pixels that are each on or off in one colour. Firmware
cannot close that gap. Matching the WiModem's look means a 160x80
colour TFT instead. Those are SPI, not I2C, so the display port would
carry six wires instead of four (3.3V, GND, clock, data, D/C, reset),
and the firmware would need a second driver and fonts with shading.
Decided 2026-12-14: the OLED stays, and goes into the final design.

Firmware 0.7.0 on the modem (2026-12-14): after a power cycle the
display shows "Ready", and the modem answers pings (20 of 20, 14 ms).
The user then reported that everything works, without saying which
tests that covers.

Firmware 0.8.0 on the modem (2026-12-14): loaded over WiFi. The modem
answered pings again 6 seconds after the update finished, without a
power cycle. The user saw the lights on the display and found the
screen too crowded.

Firmware 0.9.0 on the modem (2026-12-14): loaded over WiFi, and again
the modem was back on the network 6 seconds after the update.

Firmware 0.10.0 on the modem (2026-12-14): loaded over WiFi, back on
the network 6 seconds after the update.

Firmware 0.11.0 on the modem (2026-12-14): loaded over WiFi, back on
the network 6 seconds after the update.

Firmware 0.11.1 on the modem (2026-12-14): loaded over WiFi, back on
the network 5 seconds after the update. The signature in the firmware
was compared with the site's text and is the same. The user then made
a call with it and reported the dial command staying at the top after
the disconnect, so the display, the call screens and the return to
"Ready" work.

Firmware 0.11.2 on the modem (2026-12-14): loaded over WiFi, back on
the network 5 seconds after the update. Not yet reported: that the top
is now empty after a disconnect, and the other tests.

Firmware 0.12.0 on the modem (2026-12-14): loaded over WiFi, back on
the network 6 seconds after the update. The user reported the ticker
tearing badly (see "Tearing" above). Firmware 0.12.1 on the modem
(2026-12-14): loaded over WiFi, back on the network 5 seconds after
the update. The user reported that the scrolling works, and stray
copies of other parts of the picture (see "Tearing" above). Firmware
0.12.2 on the modem (2026-12-14): loaded over WiFi, back on the
network 6 seconds after the update. The user reported "it works now"
(2026-12-14), with the bus at 400 kHz on jumper wires of about 20 cm.
Not yet reported: tests 17 and 19.

Photos from the user (2026-12-14, taken for the project log on
sych0.net) show these working on the real hardware:

- The start-up screen, with every part readable on the panel, the
  5-pixel tagline included, and "v0.11.2" and the copyright line in
  their corners (test 14).
- `ATI` on 0.11.1 opening with the signature, its lines lined up, and
  the whole page on one screen (test 15). The page gives the rate
  measured on BAUDOUT- as 153590 Hz at 9600 baud, and a signal of
  -43 dBm.
- "Ready" with the network's name at the bottom left and 9600 at the
  bottom right.
- A BBS's log-in screen on the 486c, in colour.

One photo, of "Connecting...", has no host on the top line. It is most
likely the camera and not the display: that photo was exposed for
1/120 s, which is shorter than one refresh of the panel (roughly 11 ms,
estimated from the controller's settings), and the dark part is the top
quarter of the screen, as a part-frame capture would give. The other
photos were exposed for 1/24 to 1/40 s and show whole pictures. Not yet
confirmed by eye: that the host is on the top line while dialling.

**Open problem: the modem did not come back after the 0.7.0 update.**
The update tool reported success and the modem left the network, as it
does when it restarts, but it never rejoined: no ping for over ten
minutes, and the display stayed on "Updating", the picture 0.6.0 drew
when the update began. Switching the 486c off and on brought it back,
running 0.7.0. So 0.7.0 starts from power-on; what failed is the
restart that follows an update, in a state where nothing reached the
display or the network. The cause is not known. The restart reason that
`ATI` reports was not read before the power cycle, which erased it. The
0.5.0 to 0.6.0 update earlier the same day restarted normally; the
differences this time were that the firmware doing the restart (0.6.0)
had the display task running, and that the display was lit during the
restart. Candidates, none tested: a hang in the restart itself; the 5V
rail dipping when WiFi starts with the display already lit (a brownout
loop); the display's I2C lines left mid-transfer by the restart. Next
step: `AT$REBOOT` from a terminal, which is the same kind of restart.
If the modem comes back, try it again; if it hangs, repeat with the
display's VCC wire pulled to see whether the display matters. Until
this is understood, expect to power-cycle after an update.

It did not happen again at the next nine updates (0.8.0 to 0.12.2,
the same day): each time the modem was back on the network 5 or 6
seconds after the update, with the display wired and lit as before. So
a restart with the display lit can work, and the failure is one in
ten so far, not every time.
From 0.8.0 the firmware counts its starts and keeps the reasons for the
last six in flash, where a power cycle does not erase them (`ATI2`,
"Starts:"). After another hang and power cycle that line tells the
cases apart: a long run of "brownout", "crash" or "watchdog" means the
firmware kept starting and failing; a count that went up by one, for
the power-on alone, means it never started at all.

The baud corner showed 1200 after that power-on, with no terminal
program running, where 9600 was expected. This is the PC's rate, not a
fault: the modem has no saved baud rate. It starts at 9600 and within
about 0.3 s moves to whatever divisor the PC has programmed into the
16550 (see "Baud rate tracking"), and at that moment COM1 was set to
1200. With the terminal program running at 9600 the corner reads 9600
(seen in a photo of the display, 2026-12-14).

---

## Alternative Not Chosen: ESP32 Directly on the Bus

Having the ESP32 emulate the 16550 registers itself would save one chip,
but:

- An ISA read needs data roughly 400 ns after IOR- falls, which is marginal
  for an ESP32 polling GPIO, and needs a hardware wait-state circuit on
  BUSRDY- (pin 14) to be dependable.
- It needs about 18 GPIOs, three 74LVC245s, hardware gating of the data
  transceiver to prevent contention, and a core dedicated to polling.
- All 16550 behaviour (divisor latch, loopback, interrupt priorities,
  FIFO) has to be re-implemented and debugged against DOS software.

A Pico W would suit that approach better than an ESP32, since RP2040 PIO
handles ISA cycles with wait states (as PicoGUS and PicoMEM do).

---

## Key Risks

1. **486c slot may differ from the LTE Lite slot** — signal directions, COMMCLK and SLOT CS- pre-decode all rest on this; Phase 0a checks it
2. **IOEN- behaviour** — undocumented; the original modem leaves pin 49 unconnected and the card copies that, with a driven buffer as the fallback if reads return `FF`
3. **Pin numbering and orientation** — odd/even per the modem silkscreen, but check ground/+5V pads before ordering a PCB; a mirrored footprint puts +5V on signal pins. The receptacle's body goes on the top side (see "Physical connection")
4. **Power** — WiFi TX bursts versus a 350 mA budget
5. **ESP32 5V tolerance** — every 16550 output goes through 3.3V-powered LVC parts
6. **Signal integrity** — three ground pins and a fine-pitch connector; keep bus wiring short
7. **Display cut-out** — cutting the case's side plastic cannot be undone; settle the display's position, the room behind the plastic and the cable's route to J2 before cutting
8. **Antenna in the rear opening** — the opening is 14 mm by 25 mm and the user's antenna fills one jack's half of it; the jack is in the middle of that half across, but in height its barrel is 6.4 mm over the card and where the opening is against the card is not measured. A knuckle of 12.5 mm also clears the card by only 0.1 mm; a cut-out can be filed there (see "Rear panel: antenna and status display")
9. **MSPKDRV level on the 486c** — the pin is confirmed to drive the speaker (2026-12-09), but its input level and DC bias are not yet measured; fit the coupling capacitor before leaving it connected
10. **Card outline measured from photos** — outline, mounting points and receptacle position are good to about 0.5 mm; the user checked a full-size print against the modem and found it good (2026-12-22). Fit in the machine is not checked (see "Card board" in Phase 4)

## Shopping List

- [ ] Calipers, multimeter
- [ ] Logic analyzer, 8 channels, 24 MHz or better
- [ ] Custom breakout PCB for the original 1.27 mm receptacle (no off-the-shelf adapter fits the keyed header)
- [x] 16C550 UART: TL16C550CFNR (PLCC-44) x2 — ordered from Mouser 2026-11-11
- [x] PLCC44-DIP40 V2.0 adapter with "flash"/"51" jumpers — on hand
- [x] PLCC extraction tool — on hand
- [x] 74HCT125 (IRQ gate; IOEN- buffer only as a fallback): SN74HCT125NE4 x2 — ordered from Mouser 2026-11-11
- [x] 5V -> 3.3V buffer for the ESP32 inputs: SN74LVC245AN — on hand
- [x] ESP32 dev board — on hand: Hosyond 30-pin ESP-WROOM-32 board with
      CP2102. PCB antenna only, so it serves for prototyping
- [ ] ESP32-WROOM-32UE module (U.FL connector, a version without PSRAM)
      for the final card and the external antenna
- [ ] The other parts the card schematic adds (regulator, PLCC-44
      through-hole socket, resistor network, buttons, headers): see
      `hardware/card/wifimodem-card.pdf`; order once the schematic is agreed
- [ ] PLCC-44 through-hole socket for the 16550: Amphenol FCI 54020-44030LF, at DigiKey (the user's choice,
      2026-12-23; still made). Its drawing (54020 rev K) and its maker's 3D model were read that day: all 44 tails
      are on the footprint's holes, with the marked corner where the footprint's is. Body 23.18 mm square, 8.15 mm
      high over the card; tails 0.45 x 0.25 mm and 3.2 mm long; holes of 1.00 +0.10 -0.00 mm, which the board has
      since then. Another that fits the same holes: Mill-Max 940-44-044-24-000000, at DigiKey and Mouser, 8.26 mm
      high (catalog page 144: same pattern and pin numbers, holes of 0.89 mm or more; Mill-Max's page carries a
      discontinuation notice)
- [ ] RP-SMA jack for the card, right angle, through-hole, the plain kind and not the bulkhead kind: Amphenol RF
      132136RP, or TE/Linx CONREVSMA002 (not its -SMD version); both drawings fit the board (checked 2026-12-23).
      The user has the antenna (2026-12-23): check that it is RP-SMA, with a hole and not a pin in the middle of
      its connector
- [ ] Two metal threaded standoffs for the shield, as high as the modem's (about 5 mm, to measure), with screws
- [ ] U.FL socket for the card (Hirose U.FL-R-SMT-1) and a U.FL to U.FL cable of 5 to 10 cm
- [ ] RGB lamp, 5 mm, four leads, common cathode, diffused (Kingbright WP154A4SUREQBFZGC or the like), and
      two 220 ohm resistors
- [ ] ESP-Prog, or a 3.3 V USB serial adapter, for the flashing header J3
- [x] SSD1306 I2C OLED module, 128x64 — on hand: 0.96" board, 4 pins (GND, VCC, SCL, SDA)
- [ ] 4-wire cable of about 10 cm from J2 to the display, and its connector (type not decided)
- [ ] 100 ohm resistors and 4.7K pull-ups for the display lines
- [ ] Piece for the lamp's half of the phone-jack opening, clear of the sliding door (3D print)
- [x] 1.8432 MHz oscillator (only if pin 21 has no clock): ECS-100AX-018, 5V DIP-14 can — ordered from Mouser 2026-11-11
- [x] Address decoder (only if SLOT CS- is not pre-decoded): CD74HCT688EE4, DIP-20 — ordered from Mouser 2026-11-11
- [x] Inverter (only if SLOT RST is active low): SN74HCT04N — ordered from Mouser 2026-11-11
- [x] 470 uF 25V electrolytic x2 (Vishay MAL219056471E3; fit one only) — ordered from Mouser 2026-11-11
- [x] 100 nF X7R leaded x10 (Vishay K104K15X7RF5TL2) — ordered from Mouser 2026-11-11
- [ ] Breadboard, short jumpers, resistors (100 ohm, 4.7K, 10K)
- [ ] Speaker audio: 1K resistor, 47 nF capacitor, 1 uF film or ceramic capacitor, 10K trimmer for breadboarding
