# Compaq WiFi Modem Project

ESP32-based WiFi modem for the Compaq Portable 486c Enhanced Options Slot (50-pin proprietary ISA-like bus).

## Key Reference Files

- `reference/Compaq_Enhanced_Options_Slot_Reference.md` — 50-pin pinout and signal descriptions
- `reference/128984-001_Portable_486C_Reference_Guide_199111.pdf` — Full Compaq Portable 486c manual
- `reference/8977986.pdf` — Compaq LTE Lite service/expansion options guide
- `reference/photos/` — Photos of the slot header (J22) and the original Compaq modem, indexed in the slot reference file
- `reference/datasheets/` — Datasheets for the 16550, glue logic and oscillator, and the ESP32 dev board pinout
- `hardware/breadboard/breadboard-wiring.html` — Pin-by-pin breadboard wiring diagram for Phases 0b and 1
- `PLAN.md` — Phased implementation plan (Phase 0-4)

## Project Status

Phase 0b complete (2026-11-30): the 16550 on the breadboard works as COM1 on the 486c, including interrupts. Next is Phase 1 (ESP32 serial link). No firmware written yet.

## Architecture

- A real 16C550 UART (5V) sits on the 50-pin Enhanced Options Slot at a standard COM port address (on the 486c: COM1 = 0x3F8, IRQ4, assigned by the EISA Configuration Utility; the integrated serial port holds COM2)
- The ESP32 connects to the UART's serial side (TTL serial + modem control lines), with 3.3V-powered 74LVC parts shifting the UART's 5V outputs down
- ESP32 firmware bridges serial to WiFi TCP connections and implements the Hayes AT command set for DOS terminal software
- Dial and handshake sounds go from the ESP32's DAC (GPIO25) to the system speaker through slot pin 25 (MSPKDRV), and the firmware takes several seconds over dialling as a real modem does, even with the speaker muted (see PLAN.md, "Speaker audio" and "Dialling sequence"). Pin 25 is not yet verified on the 486c
- The ESP32 does not touch the bus; emulating the 16550 on the bus was considered and rejected (see PLAN.md)
- Slot signal directions come from the LTE Lite guide and are not yet verified on the 486c
