#!/usr/bin/env python3
"""Generate the schematic of the final WiFi modem card (KiCad 10).

    python3 gen_schematic.py

Writes next to this script:

    wifimodem-card.kicad_sym    project symbol library (every symbol used)
    wifimodem-card.kicad_sch    the schematic, one A4 sheet
    wifimodem-card.kicad_pro    project file (only if it does not exist)
    sym-lib-table               points KiCad at the symbol library
    fp-lib-table                points KiCad at the footprint library

and then, if kicad-cli is on the path, saves both KiCad files in KiCad's
own format, runs the electrical rules check, compares the netlist with
the breadboard wire list (check_netlist.py) and exports
wifimodem-card.pdf and wifimodem-card.png.

The drawing is laid out by hand below, in millimetres on KiCad's 1.27 mm
grid. Symbols are defined here as well, because KiCad's stock libraries
are not installed on the machine this was written on. Pin numbers were
checked against the datasheets: TL16C550C (FN package), SN74HCT125,
SN74LVC245A, ESP32-WROOM-32E/32UE v2.1 (table 3) and LD1117 / LM1117
(TO-220: 1 ground, 2 output and tab, 3 input).

Every part carries the name of its footprint (FOOTPRINTS below). The
footprints are in wifimodem-card.pretty, which gen_board.py fills, and
gen_board.py lays the board out from this schematic's netlist.

Circuit: the breadboard circuit that works in the 486c (PLAN.md, Phases
0b to 3), with these changes for the card:
  - the 16550 sits in its own PLCC-44 socket, so U1 carries FN pin numbers;
  - a bare ESP32-WROOM-32UE module (U4) replaces the dev board, which adds
    the 3.3 V regulator U5, the reset and boot parts, and J3 for flashing;
  - RN1 holds the 16550's inputs inactive while the ESP32 is in reset;
  - the speaker network R1/C1/C2 and the display port J2 from PLAN.md;
  - an antenna jack J4 at the card's rear end, in the place of one of
    the modem's two telephone jacks, set back so that its barrel ends
    where their faces were. The module's own antenna connector is on top
    of the module, so a short cable brings the signal from there to J5;
  - a status lamp D1 in the other telephone jack's place: an RGB lamp on
    IO2 (the firmware's WiFi light), IO32 and IO33.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = "wifimodem-card"
LIB = NAME
REV = "A"
DATE = "2026-12-22"

P = 2.54        # pin pitch
PL = 3.81       # pin length on the box symbols
FS = 1.27       # text size
LABEL = 1.0     # net labels: small enough that the bar over an active-low name clears the wire above

_NS = uuid.UUID("3d0c7f0e-5a55-4a3e-9d7c-0b6f1c2f4e10")
_count = [0]


def uid(tag=""):
    """Stable ids, so regenerating gives the same file."""
    _count[0] += 1
    return str(uuid.uuid5(_NS, "%d:%s" % (_count[0], tag)))


ROOT = str(uuid.uuid5(_NS, "root"))


def num(v):
    s = ("%.4f" % round(v + 0.0, 4)).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def qs(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def effects(size=FS, justify=None, hide=False, bold=False):
    s = "(effects (font (size %s %s)%s)" % (num(size), num(size), " (bold yes)" if bold else "")
    if justify:
        s += " (justify %s)" % justify
    if hide:
        s += " (hide yes)"
    return s + ")"


def key(x, y):
    return (round(x, 2), round(y, 2))


# ------------------------------------------------------------- symbols
def rect(x1, y1, x2, y2, width=0.254, fill="background"):
    return "(rectangle (start %s %s) (end %s %s) (stroke (width %s) (type default)) (fill (type %s)))" % (
        num(x1), num(y1), num(x2), num(y2), num(width), fill)


def poly(pts, width=0.254, fill="none"):
    return "(polyline (pts %s) (stroke (width %s) (type default)) (fill (type %s)))" % (
        " ".join("(xy %s %s)" % (num(x), num(y)) for x, y in pts), num(width), fill)


def circle(x, y, r, width=0.254, fill="none"):
    return "(circle (center %s %s) (radius %s) (stroke (width %s) (type default)) (fill (type %s)))" % (
        num(x), num(y), num(r), num(width), fill)


def arc(start, mid, end, width=0.254):
    return "(arc (start %s %s) (mid %s %s) (end %s %s) (stroke (width %s) (type default)) (fill (type none)))" % (
        num(start[0]), num(start[1]), num(mid[0]), num(mid[1]), num(end[0]), num(end[1]), num(width))


class Symbol:
    def __init__(self, name, ref, desc="", power=False, names_offset=1.016,
                 hide_numbers=False, hide_names=False):
        self.name, self.ref, self.desc, self.power = name, ref, desc, power
        self.names_offset, self.hide_numbers, self.hide_names = names_offset, hide_numbers, hide_names
        self.gfx = {}       # unit -> [s-expressions]
        self.pins = {}      # unit -> [pin dicts]
        self.body = None    # (left, top, right, bottom) in symbol coordinates, y up

    def add_gfx(self, s, unit=1):
        self.gfx.setdefault(unit, []).append(s)

    def add_pin(self, number, name, etype, x, y, angle, length=PL, unit=1, shape="line", hide=False):
        self.pins.setdefault(unit, []).append(dict(
            number=str(number), name=name, etype=etype, x=x, y=y, angle=angle,
            length=length, shape=shape, hide=hide))

    def find(self, number):
        for unit, pins in self.pins.items():
            for p in pins:
                if p["number"] == str(number):
                    return unit, p
        raise KeyError("%s has no pin %s" % (self.name, number))

    def sexpr(self, prefix=""):
        out = ["(symbol %s" % qs(prefix + self.name)]
        if self.power:
            out.append("(power)")
        if self.hide_numbers:
            out.append("(pin_numbers (hide yes))")
        out.append("(pin_names (offset %s)%s)" % (num(self.names_offset), " (hide yes)" if self.hide_names else ""))
        out.append("(exclude_from_sim no) (in_bom yes) (on_board yes)")
        out.append("(property \"Reference\" %s (at 0 0 0) %s)" % (qs(self.ref), effects()))
        out.append("(property \"Value\" %s (at 0 0 0) %s)" % (qs(self.name), effects()))
        out.append("(property \"Footprint\" \"\" (at 0 0 0) %s)" % effects(hide=True))
        out.append("(property \"Datasheet\" \"\" (at 0 0 0) %s)" % effects(hide=True))
        out.append("(property \"Description\" %s (at 0 0 0) %s)" % (qs(self.desc), effects(hide=True)))
        for unit in sorted(set(self.gfx) | set(self.pins)):
            out.append("(symbol %s" % qs("%s_%d_1" % (self.name, unit)))
            out.extend(self.gfx.get(unit, []))
            for p in self.pins.get(unit, []):
                out.append("(pin %s %s (at %s %s %d) (length %s)%s (name %s %s) (number %s %s))" % (
                    p["etype"], p["shape"], num(p["x"]), num(p["y"]), p["angle"], num(p["length"]),
                    " (hide yes)" if p["hide"] else "", qs(p["name"]), effects(), qs(p["number"]), effects()))
            out.append(")")
        out.append("(embedded_fonts no))")
        return "\n".join(out)


def box(name, ref, width, left=(), right=(), top=(), bottom=(), hidden=(), rmin=None, rmax=None, desc=""):
    """A rectangular symbol. Its origin is the end of a left-hand pin on row 0;
    row r is r pin pitches further down the sheet.

    left, right: (row, number, name, type).  top, bottom: (x from the body's
    left edge, number, name, type).  hidden: (row, number), unconnected pads
    kept in the symbol so the netlist lists them."""
    rows = [p[0] for p in left] + [p[0] for p in right]
    rmin = min(rows) if rmin is None else rmin
    rmax = max(rows) if rmax is None else rmax
    ytop, ybot = (1 - rmin) * P, -(rmax + 1) * P
    s = Symbol(name, ref, desc)
    s.body = (PL, ytop, PL + width, ybot)
    s.add_gfx(rect(PL, ytop, PL + width, ybot))
    for r, n, nm, et in left:
        s.add_pin(n, nm, et, 0, -r * P, 0)
    for r, n, nm, et in right:
        s.add_pin(n, nm, et, 2 * PL + width, -r * P, 180)
    for xo, n, nm, et in top:
        s.add_pin(n, nm, et, PL + xo, ytop + PL, 270)
    for xo, n, nm, et in bottom:
        s.add_pin(n, nm, et, PL + xo, ybot - PL, 90)
    for r, n in hidden:
        s.add_pin(n, "NC", "no_connect", 0, -r * P, 0, hide=True)
    return s


IN, OUT, BI, TRI, PAS, PWI, PWO = ("input", "output", "bidirectional", "tri_state",
                                   "passive", "power_in", "power_out")

# J1, the slot. Used pins face the UART in the order the UART wants them;
# the 27 pins the card does not use are on the left.
J1_UNUSED = [
    (14, "~{BUSRDY}"), (22, "RSVD"), (23, "~{WAKEUP}"), (24, "SLOT ON"), (28, "DMA"),
    (29, "D15"), (30, "D14"), (31, "D13"), (32, "D12"), (33, "D11"), (34, "D10"), (35, "D9"), (36, "D8"),
    (37, "A3"), (38, "A4"), (39, "A5"), (40, "A6"), (41, "A7"), (42, "A8"), (43, "A9"),
    (44, "~{SLOT DMA}"), (45, "T-C"), (46, "SLOT IRQB"), (47, "~{I/O16}"), (48, "SLOT DRQ"),
    (49, "~{SLOT IOEN}"), (50, "SLOT DAK")]
SYM_J1 = box(
    "EOS_Slot_2x25", "J", 25.4,
    left=[(-2 + i, n, nm, PAS) for i, (n, nm) in enumerate(J1_UNUSED)],
    right=[(i, 2 + i, "D%d" % i, PAS) for i in range(8)] + [
        (9, 18, "A0", PAS), (10, 19, "A1", PAS), (11, 20, "A2", PAS),
        (13, 10, "~{SLOT CS}", PAS), (14, 12, "~{IOR}", PAS), (15, 11, "~{IOW}", PAS),
        (17, 17, "SLOT RST", PAS), (18, 21, "COMMCLK", PAS),
        (20, 13, "SLOT IRQA", PAS), (22, 25, "MSPKDRV", PAS)],
    top=[(15.24, 15, "+5V", PAS), (20.32, 16, "+5V", PAS)],
    bottom=[(13.97, 1, "GND", PAS), (17.78, 26, "GND", PAS), (21.59, 27, "GND", PAS)],
    desc="Compaq Enhanced Options Slot, 2x25 receptacle, 1.27 mm pitch, odd/even numbering")

# U1, TL16C550C in the FN (PLCC-44) package. Pins 1, 12, 23, 34 are NC.
SYM_U1 = box(
    "TL16C550CFN", "U", 25.4,
    left=[(-3, 14, "CS0", IN), (-2, 15, "CS1", IN)] + [(i, 2 + i, "D%d" % i, BI) for i in range(8)] + [
        (9, 31, "A0", IN), (10, 30, "A1", IN), (11, 29, "A2", IN),
        (13, 16, "~{CS2}", IN), (14, 24, "~{RD1}", IN), (15, 20, "~{WR1}", IN),
        (17, 39, "MR", IN), (18, 18, "XIN", IN), (19, 19, "XOUT", OUT),
        (21, 25, "RD2", IN), (22, 21, "WR2", IN), (23, 28, "~{ADS}", IN)],
    right=[(0, 13, "SOUT", OUT), (1, 36, "~{RTS}", OUT), (2, 37, "~{DTR}", OUT),
           (3, 17, "~{BAUDOUT}", OUT), (4, 10, "RCLK", IN),
           (6, 38, "~{OUT1}", OUT), (7, 27, "~{TXRDY}", OUT), (8, 32, "~{RXRDY}", OUT), (9, 26, "DDIS", OUT),
           (11, 41, "~{DSR}", IN),
           (14, 11, "SIN", IN), (15, 40, "~{CTS}", IN), (16, 42, "~{DCD}", IN), (17, 43, "~{RI}", IN),
           (20, 33, "INTRPT", OUT), (23, 35, "~{OUT2}", OUT)],
    top=[(20.32, 44, "VCC", PWI)], bottom=[(12.7, 22, "VSS", PWI)],
    hidden=[(25, 1), (26, 12), (27, 23), (28, 34)], rmin=-3, rmax=23,
    desc="16550 UART with FIFOs, 5 V, PLCC-44")

# U3, 74LVC245A with DIR tied for A to B, so A is drawn as inputs and B as outputs.
SYM_U3 = box(
    "74LVC245A", "U", 20.32,
    left=[(-2, 1, "DIR", IN)] + [(i, 2 + i, "A%d" % (i + 1), IN) for i in range(8)] + [(8, 19, "~{OE}", IN)],
    right=[(i, 18 - i, "B%d" % (i + 1), TRI) for i in range(8)],
    top=[(15.24, 20, "VCC", PWI)], bottom=[(10.16, 10, "GND", PWI)],
    desc="Octal bus transceiver, 5 V tolerant inputs, powered at 3.3 V, DIP-20")

# U4, ESP32-WROOM-32UE. Pin numbers from the module datasheet, table 3.
# The pins below the ones the breadboard uses. IO32 and IO33 drive the lamp; the rest stay open.
U4_UNUSED = [(4, "SENSOR_VP", IN), (5, "SENSOR_VN", IN), (8, "IO32", BI), (9, "IO33", BI),
             (13, "IO14", BI), (14, "IO12", BI), (16, "IO13", BI), (23, "IO15", BI),
             (26, "IO4", BI), (29, "IO5", BI), (37, "IO23", BI)]
SYM_U4 = box(
    "ESP32-WROOM-32UE", "U", 30.48,
    left=[(0, 27, "IO16", BI), (1, 31, "IO19", BI), (2, 6, "IO34", IN), (3, 7, "IO35", IN),
          (14, 28, "IO17", BI), (15, 30, "IO18", BI), (16, 12, "IO27", BI), (17, 11, "IO26", BI),
          (21, 10, "IO25", BI)],
    right=[(0, 33, "IO21", BI), (1, 36, "IO22", BI),
           (9, 3, "EN", IN), (10, 25, "IO0", BI), (11, 35, "TXD0", BI), (12, 34, "RXD0", BI),
           (14, 24, "IO2", BI)] + [(16 + i, n, nm, et) for i, (n, nm, et) in enumerate(U4_UNUSED)],
    top=[(25.4, 2, "3V3", PWI)],
    bottom=[(7.62, 1, "GND", PWI), (12.7, 15, "GND", PWI), (17.78, 38, "GND", PWI), (22.86, 39, "GND", PWI)],
    hidden=[(5 + i, n) for i, n in enumerate((17, 18, 19, 20, 21, 22, 32))], rmin=-2, rmax=26,
    desc="ESP32 WiFi module with U.FL antenna connector. Pad 39 is the ground pad under the module")

# Pins 1 to 4 are in the order of the OLED module's own header (GND, VCC, SCL,
# SDA), so the cable between them is wired straight through. Drawn with pin 4
# at the top, which lets SDA and SCL run straight in from the module.
SYM_J2 = box("Conn_01x04", "J", 7.62,
             left=[(0, 4, "SDA", PAS), (1, 3, "SCL", PAS), (2, 2, "+3V3", PAS), (3, 1, "GND", PAS)],
             desc="1x4 pin header, 2.54 mm, pins in the order of the OLED module's header")
SYM_J3 = box("Conn_02x03", "J", 12.7,
             left=[(0, 1, "EN", PAS), (1, 3, "TXD", PAS), (2, 5, "RXD", PAS)],
             right=[(0, 2, "VDD", PAS), (1, 4, "GND", PAS), (2, 6, "IO0", PAS)],
             desc="2x3 pin header, 2.54 mm, signals in the order of the ESP-Prog program header")


def make_gate():
    """74HCT125: four buffers with active-low enables, and the power unit."""
    s = Symbol("74HCT125", "U", "Quad bus buffer, 3-state, TTL input levels, DIP-14")
    for unit, (oe, a, y) in enumerate(((1, 2, 3), (4, 5, 6), (10, 9, 8), (13, 12, 11)), start=1):
        s.add_gfx(poly([(-3.81, 3.81), (-3.81, -3.81), (3.81, 0), (-3.81, 3.81)], fill="background"), unit)
        s.add_pin(a, "~", IN, -7.62, 0, 0, 3.81, unit)
        s.add_pin(y, "~", TRI, 7.62, 0, 180, 3.81, unit)
        s.add_pin(oe, "~", IN, 0, -7.62, 90, 5.715, unit, shape="inverted")
    s.add_gfx(rect(-3.81, 5.08, 3.81, -5.08), 5)
    s.add_pin(14, "VCC", PWI, 0, 7.62, 270, 2.54, 5)
    s.add_pin(7, "GND", PWI, 0, -7.62, 90, 2.54, 5)
    return s


def make_reg():
    s = Symbol("LD1117V33", "U", "3.3 V 800 mA regulator, TO-220. The tab is the output")
    s.add_gfx(rect(-5.08, 2.54, 5.08, -2.54))
    s.add_pin(3, "VI", PWI, -7.62, 0, 0, 2.54)
    s.add_pin(2, "VO", PWO, 7.62, 0, 180, 2.54)
    s.add_pin(1, "GND", PWI, 0, -5.08, 90, 2.54)
    return s


def two_pin(name, ref, desc, gfx, half=3.81, length=1.27, vertical=True):
    s = Symbol(name, ref, desc, names_offset=0, hide_numbers=True, hide_names=True)
    for g in gfx:
        s.add_gfx(g)
    if vertical:
        s.add_pin(1, "~", PAS, 0, half, 270, length)
        s.add_pin(2, "~", PAS, 0, -half, 90, length)
    else:
        s.add_pin(1, "~", PAS, -half, 0, 0, length)
        s.add_pin(2, "~", PAS, half, 0, 180, length)
    return s


ZIGZAG = [(0, 2.54), (0, 2.286), (1.016, 1.905), (-1.016, 1.143), (1.016, 0.381), (-1.016, -0.381),
          (1.016, -1.143), (-1.016, -1.905), (0, -2.286), (0, -2.54)]
SYM_R = two_pin("R", "R", "Resistor", [poly(ZIGZAG)])
SYM_C = two_pin("C", "C", "Capacitor, no polarity", [
    poly([(-2.032, 0.762), (2.032, 0.762)], 0.508), poly([(-2.032, -0.762), (2.032, -0.762)], 0.508)],
    length=2.794)
SYM_CP = two_pin("CP", "C", "Electrolytic capacitor, pin 1 positive", [
    rect(-2.286, 1.016, 2.286, 0.508, 0.254, "none"), rect(-2.286, -0.508, 2.286, -1.016, 0.254, "outline"),
    poly([(-1.778, 2.286), (-0.762, 2.286)]), poly([(-1.27, 2.794), (-1.27, 1.778)])], length=2.794)
SYM_SW = two_pin("SW_Push", "SW", "Push button, normally open", [
    circle(-2.032, 0, 0.508), circle(2.032, 0, 0.508),
    poly([(-2.54, 1.27), (2.54, 1.27)]), poly([(0, 1.27), (0, 3.048)])], half=5.08, length=2.54, vertical=False)
SYM_JP = two_pin("Jumper_2", "JP", "Two-pin header with a jumper", [
    circle(-1.27, 0, 0.508), circle(1.27, 0, 0.508), arc((-1.27, 1.016), (0, 1.778), (1.27, 1.016))],
    length=2.032, vertical=False)


def make_coax(name, desc, side):
    """A coaxial connector: pin 1 the centre contact, on the left (side -1) or
    the right (side 1); pin 2 the shell, at the bottom."""
    s = Symbol(name, "J", desc, names_offset=0, hide_names=True)
    s.add_gfx(circle(0, 0, 1.778))
    s.add_gfx(circle(0, 0, 0.508, fill="outline"))
    s.add_gfx(poly([(side * 2.54, 0), (side * 0.508, 0)]))
    s.add_pin(1, "In", PAS, side * 5.08, 0, 0 if side < 0 else 180, 2.54)
    s.add_pin(2, "Ext", PAS, 0, -5.08, 90, 3.302)
    return s


# D1's pins are numbered along its row of leads. Pin 2, the longest lead, is the common
# cathode on every four-lead lamp of this kind; pin 1 is red; which of pins 3 and 4 is
# green and which is blue depends on the maker.
SYM_RGB = box("LED_RGB_common_cathode", "D", 10.16,
              left=[(0, 1, "A1", PAS), (2, 3, "A3", PAS), (4, 4, "A4", PAS)],
              right=[(2, 2, "K", PAS)],
              desc="RGB LED, 5 mm, four leads, common cathode on pin 2")
SYM_SMA = make_coax("Conn_Coaxial_RP-SMA", "RP-SMA jack, right angle, through-hole: 1 centre contact, 2 shell", -1)
SYM_UFL = make_coax("Conn_Coaxial_U.FL", "U.FL socket, surface mount: 1 centre contact, 2 shell", 1)


def power_symbol(name, gfx, flag=False):
    s = Symbol(name, "#FLG" if flag else "#PWR", "Power flag" if flag else "Power symbol",
               power=True, names_offset=0, hide_numbers=True, hide_names=True)
    for g in gfx:
        s.add_gfx(g)
    s.add_pin(1, name, PWO if flag else PWI, 0, 0, 90 if flag else 270, 0, hide=not flag)
    return s


_ARROW = [poly([(0, 0), (0, 1.27)], 0), poly([(-0.762, 1.27), (0, 2.54), (0.762, 1.27)], 0)]
SYM_5V = power_symbol("+5V", _ARROW)
SYM_3V3 = power_symbol("+3V3", _ARROW)
SYM_GND = power_symbol("GND", [poly([(0, 0), (0, -1.27), (1.27, -1.27), (0, -2.54), (-1.27, -1.27), (0, -1.27)], 0)])
SYM_FLAG = power_symbol("PWR_FLAG", [poly([(0, 0), (0, 1.27), (-1.016, 1.905), (0, 2.54),
                                           (1.016, 1.905), (0, 1.27)], 0)], flag=True)


def make_network():
    """Six resistors to one common line. Origin: the end of pin 2."""
    s = Symbol("R_Network06", "RN", "Six resistors with one common pin (pin 1), SIP-7",
               names_offset=0, hide_names=True)
    xc = 11.43
    s.add_gfx(rect(2.54, 2.54, 13.97, -5 * P - 2.54))
    s.add_gfx(poly([(xc, 2.54), (xc, -5 * P)]))
    for i in range(6):
        y = -i * P
        s.add_gfx(poly([(2.54, y)] + [(6.35 - dy, y + dx * 0.75) for dx, dy in ZIGZAG] + [(xc, y)]))
        if i < 5:
            s.add_gfx(circle(xc, y, 0.3, 0, "outline"))
        s.add_pin(2 + i, "~", PAS, 0, y, 0, 2.54)
    s.add_pin(1, "~", PAS, xc, 5.08, 270, 2.54)
    return s


SYM_RN = make_network()
SYM_U2 = make_gate()
SYM_U5 = make_reg()

SYMBOLS = [SYM_J1, SYM_U1, SYM_U2, SYM_U3, SYM_U4, SYM_U5, SYM_J2, SYM_J3, SYM_SMA, SYM_UFL, SYM_RGB, SYM_RN, SYM_R,
           SYM_C, SYM_CP, SYM_SW, SYM_JP, SYM_5V, SYM_3V3, SYM_GND, SYM_FLAG]


# --------------------------------------------------------------- sheet
def transform(rot, px, py):
    """Symbol coordinates (y up) to an offset on the sheet (y down)."""
    return {0: (px, -py), 90: (-py, -px), 180: (-px, py), 270: (py, px)}[rot]


class Sheet:
    def __init__(self):
        self.insts, self.wires, self.labels, self.ncs, self.texts = [], [], [], [], []
        self.pinpos = {}        # (ref, pin number) -> point
        self.npwr = self.nflg = 0

    def place(self, sym, ref, value, x, y, rot=0, unit=1, fields=()):
        """fields: (name, x, y, justify or None), positions on the sheet.
        Reference and Value are hidden unless listed."""
        shown = {f[0]: f for f in fields}
        self.insts.append(dict(sym=sym, ref=ref, value=value, x=x, y=y, rot=rot, unit=unit, shown=shown))
        for p in sym.pins.get(unit, []):
            dx, dy = transform(rot, p["x"], p["y"])
            k = (ref, p["number"])
            assert k not in self.pinpos, k
            self.pinpos[k] = key(x + dx, y + dy)

    def pin(self, ref, number):
        return self.pinpos[(ref, str(number))]

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            a, b = key(*a), key(*b)
            assert a != b and (a[0] == b[0] or a[1] == b[1]), (a, b)
            self.wires.append((a, b))

    def label(self, name, x, y, left=False):
        """Text runs right from the point, or left of it with left=True."""
        self.labels.append((name, key(x, y), left))

    def nc(self, *pts):
        self.ncs.extend(key(*p) for p in pts)

    def text(self, s, x, y, size=FS, bold=False, justify="left top"):
        self.texts.append((s, x, y, size, bold, justify))

    def power(self, sym, x, y, show=True):
        if sym is SYM_FLAG:
            self.nflg += 1
            ref = "#FLG%02d" % self.nflg
        else:
            self.npwr += 1
            ref = "#PWR%02d" % self.npwr
        dy = 3.81 if sym is SYM_GND else -3.556
        if sym is SYM_FLAG:
            dy = -3.81
        self.place(sym, ref, sym.name, x, y, fields=[("Value", x, y + dy, None)] if show else [])

    # -- helpers for parts
    def ic(self, sym, ref, value, x, y):
        top = y - sym.body[1]
        self.place(sym, ref, value, x, y, fields=[
            ("Reference", x + PL, top - 3.3, "left bottom"), ("Value", x + PL, top - 0.9, "left bottom")])

    def vert(self, sym, ref, value, x, y, side="right", show_value=True, rot=0):
        """Two-pin part standing upright, text beside it."""
        dx, just = (2.3, "left") if side == "right" else (-2.3, "right")
        f = [("Reference", x + dx, y - 1.1 if show_value else y, just)]
        if show_value:
            f.append(("Value", x + dx, y + 1.3, just))
        self.place(sym, ref, value, x, y, rot=rot, fields=f)

    def horiz(self, sym, ref, value, x, y, below=False, rot=90, show_value=True, split=2.6, gap=0.0):
        """Two-pin part lying flat, reference and value on one line above or below."""
        ty = y + 2.5 + gap if below else y - 2.3 - gap
        f = [("Reference", x - split if show_value else x, ty, None)]
        if show_value:
            f.append(("Value", x + split - 0.2, ty, None))
        self.place(sym, ref, value, x, y, rot=rot, fields=f)

    # -- output
    def finish_wires(self):
        """Split wires wherever another wire or a pin ends on them, and work
        out where junction dots belong."""
        pins = set(self.pinpos.values())
        ends = set(pins)
        for a, b in self.wires:
            ends.update((a, b))
        segs = []
        for a, b in self.wires:
            if a[0] == b[0]:
                inner = sorted(p for p in ends if p[0] == a[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1]))
            else:
                inner = sorted(p for p in ends if p[1] == a[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]))
            chain = sorted([a, b] + inner)
            segs.extend(zip(chain, chain[1:]))
        count = {}
        for a, b in segs:
            count[a] = count.get(a, 0) + 1
            count[b] = count.get(b, 0) + 1
        dots = sorted(p for p, n in count.items() if n >= 3 or (n >= 2 and p in pins))
        return segs, dots

    def sexpr(self):
        out = ["(kicad_sch (version 20250114) (generator \"eeschema\") (generator_version \"9.0\")",
               "(uuid %s) (paper \"A4\")" % qs(ROOT),
               "(title_block (title \"Compaq WiFi modem card\") (date %s) (rev %s)" % (qs(DATE), qs(REV)),
               "(comment 1 \"For the Enhanced Options Slot of the Compaq Portable 486c\")",
               "(comment 2 \"Generated by gen_schematic.py - edit that, not this file\"))",
               "(lib_symbols"]
        out.extend(s.sexpr(LIB + ":") for s in SYMBOLS)
        out.append(")")
        for s, x, y, size, bold, justify in self.texts:
            out.append("(text %s (exclude_from_sim no) (at %s %s 0) %s (uuid %s))" % (
                qs(s), num(x), num(y), effects(size, justify, bold=bold), qs(uid("text"))))
        segs, dots = self.finish_wires()
        for x, y in dots:
            out.append("(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid %s))" % (num(x), num(y), qs(uid("j"))))
        for x, y in self.ncs:
            out.append("(no_connect (at %s %s) (uuid %s))" % (num(x), num(y), qs(uid("nc"))))
        for (x1, y1), (x2, y2) in segs:
            out.append("(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))" % (
                num(x1), num(y1), num(x2), num(y2), qs(uid("w"))))
        for name, (x, y), left in self.labels:
            out.append("(label %s (at %s %s %d) %s (uuid %s))" % (
                qs(name), num(x), num(y), 180 if left else 0,
                effects(LABEL, "right bottom" if left else "left bottom"), qs(uid("l"))))
        for i in self.insts:
            sym = i["sym"]
            out.append("(symbol (lib_id %s) (at %s %s %d) (unit %d)" % (
                qs(LIB + ":" + sym.name), num(i["x"]), num(i["y"]), i["rot"], i["unit"]))
            out.append("(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid %s)" % qs(uid(i["ref"])))
            # A field on a part turned 90 or 270 degrees is stored turned as well.
            fang = 90 if i["rot"] in (90, 270) else 0
            for fname, text in (("Reference", i["ref"]), ("Value", i["value"])):
                if fname in i["shown"]:
                    _, fx, fy, just = i["shown"][fname]
                    out.append("(property %s %s (at %s %s %d) %s)" % (
                        qs(fname), qs(text), num(fx), num(fy), fang, effects(justify=just)))
                else:
                    out.append("(property %s %s (at %s %s 0) %s)" % (
                        qs(fname), qs(text), num(i["x"]), num(i["y"]), effects(hide=True)))
            for fname, text in (("Footprint", footprint_of(i["ref"])), ("Datasheet", ""),
                                ("Description", sym.desc)):
                out.append("(property %s %s (at %s %s 0) %s)" % (
                    qs(fname), qs(text), num(i["x"]), num(i["y"]), effects(hide=True)))
            for p in sym.pins.get(i["unit"], []):
                out.append("(pin %s (uuid %s))" % (qs(p["number"]), qs(uid("p"))))
            out.append("(instances (project %s (path %s (reference %s) (unit %d)))))" % (
                qs(NAME), qs("/" + ROOT), qs(i["ref"]), i["unit"]))
        out.append("(sheet_instances (path \"/\" (page \"1\")))")
        out.append("(embedded_fonts no))")
        return "\n".join(out) + "\n"


# -------------------------------------------------------------- layout
Y0 = 38.1                                   # row 0: D0, SOUT, IO16
XJ1, XU1, XU3, XU4 = 16.51, 69.85, 130.81, 185.42   # left pin ends


def row(r):
    return round(Y0 + r * P, 2)


# ---------------------------------------------------------- footprints
# Reference -> footprint in wifimodem-card.pretty. All but five are copies
# from KiCad's own library; EOS_Receptacle_2x25_P1.27mm,
# ESP32-WROOM-32UE_SolderHole, LED_D5.0mm-4_RGB_BentLeads,
# SMA_Amphenol_901-143_Horizontal_NoEdge and PLCC-44_THT-Socket_Hole1.0mm
# are written by gen_board.py.
_R = "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
_R7 = "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
_C = "C_Disc_D5.0mm_W2.5mm_P5.00mm"
FOOTPRINTS = {
    "J1": "EOS_Receptacle_2x25_P1.27mm",
    "U1": "PLCC-44_THT-Socket_Hole1.0mm",   # KiCad's, with the 1.0 mm holes Amphenol FCI's 54020-44030LF asks for
    "U2": "DIP-14_W7.62mm_Socket",
    "U3": "DIP-20_W7.62mm_Socket",
    "U4": "ESP32-WROOM-32UE_SolderHole",
    "U5": "TO-220-3_Horizontal_TabDown",
    "J2": "PinHeader_1x04_P2.54mm_Horizontal",
    "J3": "PinHeader_2x03_P2.54mm_Vertical",
    "JP1": "PinHeader_1x02_P2.54mm_Vertical",
    "RN1": "R_Array_SIP7",
    "R1": _R, "R8": _R, "R9": _R,
    "R2": _R7, "R3": _R7, "R4": _R7, "R5": _R7,     # leads bent closer: they stand in a narrow column
    "R10": _R7, "R11": _R7,
    "J4": "SMA_Amphenol_901-143_Horizontal_NoEdge", # the plain right-angle through-hole jack, not the long
                                                    # bulkhead one: four legs on a 5.08 mm square round the pin.
                                                    # Amphenol RF 132136RP's drawing asks for these very holes
    "J5": "U.FL_Hirose_U.FL-R-SMT-1_Vertical",
    "C1": _C, "C2": _C, "C3": _C, "C4": _C, "C5": _C, "C8": _C, "C9": _C, "C10": _C,
    "C6": "CP_Radial_D10.0mm_P5.00mm",     # the 470 uF on hand: 10 mm can, 5 mm lead pitch (taken from
                                            # distributors' figures for Vishay's 470 uF 25 V radials; not measured)
    "C7": "CP_Radial_D6.3mm_P2.50mm",
    "D1": "LED_D5.0mm-4_RGB_BentLeads",
    "SW1": "SW_PUSH_6mm", "SW2": "SW_PUSH_6mm",
}


def footprint_of(ref):
    name = FOOTPRINTS.get(ref, "")
    return LIB + ":" + name if name else ""


def build():
    s = Sheet()
    pin = s.pin

    # ---------------- J1, the slot
    s.place(SYM_J1, "J1", "EOS slot 2x25", XJ1, Y0, fields=[
        ("Reference", XJ1, row(-3) - 3.3, "left bottom"), ("Value", XJ1, row(-3) - 0.9, "left bottom")])
    for n, _ in J1_UNUSED:
        s.nc(pin("J1", n))
    a, b = pin("J1", 15), pin("J1", 16)
    s.wire(a, (a[0], a[1] - P), (b[0], b[1] - P), b)
    s.power(SYM_5V, (a[0] + b[0]) / 2, a[1] - P)
    g = [pin("J1", n) for n in (1, 26, 27)]
    for x, y in g:
        s.wire((x, y), (x, y + P))
    s.wire((g[0][0], g[0][1] + P), (g[2][0], g[2][1] + P))
    s.power(SYM_GND, g[1][0], g[1][1] + P)
    for n, name in ((13, "IRQA"), (25, "SPKDRV")):
        x, y = pin("J1", n)
        s.wire((x, y), (x + P, y))
        s.label(name, x + P, y)

    # ---------------- U1, the UART, and the bus straight across from J1
    s.ic(SYM_U1, "U1", "TL16C550CFN", XU1, Y0)
    bus = [(2 + i, 2 + i, "D%d" % i) for i in range(8)] + [
        (18, 31, "A0"), (19, 30, "A1"), (20, 29, "A2"), (10, 16, "~{CS}"), (12, 24, "~{IOR}"),
        (11, 20, "~{IOW}"), (17, 39, "RST"), (21, 18, "COMMCLK")]
    for j, u, name in bus:
        a, b = pin("J1", j), pin("U1", u)
        assert a[1] == b[1], name
        s.wire(a, b)
        s.label(name, a[0] + P, a[1])
    xs = XU1 - P
    for n in (14, 15):                                  # CS0, CS1 high
        s.wire(pin("U1", n), (xs, pin("U1", n)[1]))
    s.wire((xs, row(-3)), (xs, row(-2)))
    s.power(SYM_5V, xs, row(-3))
    for n in (25, 21, 28):                              # RD2, WR2, ADS- low
        s.wire(pin("U1", n), (xs, pin("U1", n)[1]))
    s.wire((xs, row(21)), (xs, row(24) + 1.27))
    s.power(SYM_GND, xs, row(24) + 1.27)
    s.nc(pin("U1", 19))                                 # XOUT
    s.power(SYM_5V, *pin("U1", 44))
    s.power(SYM_GND, *pin("U1", 22))

    xr = pin("U1", 13)[0]                               # right pin ends
    for u, a_pin, name in ((13, 2, "SOUT"), (36, 3, "~{RTS}"), (37, 4, "~{DTR}"), (17, 5, "~{BAUDOUT}")):
        s.wire(pin("U1", u), (XU3, pin("U1", u)[1]))       # to U3 pin a_pin, placed below
        s.label(name, xr + 3 * P, pin("U1", u)[1])
    s.wire(pin("U1", 10), (xr + 2 * P, row(4)), (xr + 2 * P, row(3)))     # BAUDOUT- also clocks the receiver
    s.nc(pin("U1", 38), pin("U1", 27), pin("U1", 32), pin("U1", 26))
    s.wire(pin("U1", 41), (xr + 2 * P, row(11)))        # DSR- low: always ready
    s.power(SYM_GND, xr + 2 * P, row(11))
    for u, e, name in ((11, 28, "SIN"), (40, 30, "~{CTS}"), (42, 12, "~{DCD}"), (43, 11, "~{RI}")):
        y = pin("U1", u)[1]
        s.wire(pin("U1", u), (XU4, y))
        s.label(name, xr + P, y)
        s.label(name, XU4 - P, y, left=True)

    # ---------------- U2A, the interrupt gate
    gx, gy = xr + 19.05, row(20)
    s.place(SYM_U2, "U2", "74HCT125", gx, gy, unit=1, fields=[
        ("Reference", gx + 1.2, gy - 3.6, "left"), ("Value", gx + 2.6, gy + 4.0, "left")])
    s.wire(pin("U1", 33), pin("U2", 2))
    s.label("INTRPT", xr + 1.27, gy)
    s.wire(pin("U1", 35), pin("U2", 1))
    s.label("~{OUT2}", xr + 1.27, row(23))
    x, y = pin("U2", 3)
    s.wire((x, y), (x + P, y))
    s.label("IRQA", x + P, y)

    # ---------------- U3, 5 V down to 3.3 V
    s.ic(SYM_U3, "U3", "74LVC245A", XU3, Y0)
    xs = XU3 - P
    s.wire(pin("U3", 1), (xs, row(-2)))                 # DIR high: A to B
    s.power(SYM_3V3, xs, row(-2))
    for n in (6, 7, 8, 9, 19):                          # unused inputs and OE- low
        s.wire(pin("U3", n), (xs, pin("U3", n)[1]))
    s.wire((xs, row(4)), (xs, row(8) + 3.81))
    s.power(SYM_GND, xs, row(8) + 3.81)
    s.power(SYM_3V3, *pin("U3", 20))
    s.power(SYM_GND, *pin("U3", 10))
    for a_pin, row_no in ((2, 0), (3, 1), (4, 2), (5, 3)):   # the wires drawn from U1 end on A1-A4
        assert pin("U3", a_pin) == key(XU3, row(row_no))
    for b_pin, name in ((18, "SOUT_3V3"), (17, "~{RTS}_3V3"), (16, "~{DTR}_3V3"), (15, "~{BAUDOUT}_3V3")):
        x, y = pin("U3", b_pin)
        s.wire((x, y), (XU4, y))
        s.label(name, x + P, y)
    s.nc(*[pin("U3", n) for n in (14, 13, 12, 11)])

    # ---------------- U4, the ESP32 module
    s.ic(SYM_U4, "U4", "ESP32-WROOM-32UE", XU4, Y0)
    s.power(SYM_3V3, *pin("U4", 2))
    g = [pin("U4", n) for n in (1, 15, 38, 39)]
    for x, y in g:
        s.wire((x, y), (x, y + P))
    s.wire((g[0][0], g[0][1] + P), (g[3][0], g[3][1] + P))
    s.power(SYM_GND, (g[1][0] + g[2][0]) / 2, g[0][1] + P)
    s.nc(*[pin("U4", n) for n, name, _ in U4_UNUSED if name not in ("IO32", "IO33")])

    # speaker: IO25 (DAC1) - R1 - C2 - slot pin 25, C1 to ground between them
    x, y = pin("U4", 10)
    s.wire((x, y), (x - 3.81, y))
    s.horiz(SYM_R, "R1", "1k", x - 7.62, y, split=2.2)
    s.wire((x - 11.43, y), (x - 19.05, y))
    s.wire((x - 15.24, y), (x - 15.24, y + P))
    s.vert(SYM_C, "C1", "47n", x - 15.24, y + 6.35)
    s.power(SYM_GND, x - 15.24, y + 10.16)
    s.horiz(SYM_C, "C2", "1u", x - 22.86, y, split=2.2, gap=1.3)
    s.wire((x - 26.67, y), (x - 29.21, y))
    s.label("SPKDRV", x - 29.21, y, left=True)

    # display port: pull-ups, series resistors, header J2. The display is
    # inside the case on a short cable, so the lines have no clamp diodes.
    xr = pin("U4", 33)[0]
    y0, y1 = row(0), row(1)
    xp1, xp2, xv, xj = xr + 6.35, xr + 11.43, xr + 41.91, xr + 49.53
    s.place(SYM_J2, "J2", "DISPLAY", xj, row(0), fields=[
        ("Reference", xj + PL, row(-1) - 3.3, "left bottom"), ("Value", xj + PL, row(-1) - 0.9, "left bottom")])
    s.label("SDA", xr + 1.27, y0)
    s.label("SCL", xr + 1.27, y1)
    s.horiz(SYM_R, "R2", "100R", xr + 19.05, y0)
    s.horiz(SYM_R, "R3", "100R", xr + 29.21, y1, below=True)
    s.wire((xr, y0), (xr + 15.24, y0))
    s.wire((xr + 22.86, y0), pin("J2", 4))
    s.wire((xr, y1), (xr + 25.4, y1))
    s.wire((xr + 33.02, y1), pin("J2", 3))
    yt = y0 - 11.43                                     # +3V3 rail above
    s.vert(SYM_R, "R4", "4k7", xp1, y0 - 7.62, side="left")
    s.vert(SYM_R, "R5", "4k7", xp2, y0 - 7.62)
    s.wire((xp1, y0), (xp1, y0 - 3.81))
    s.wire((xp2, y1), (xp2, y0 - 3.81))
    s.wire((xp1, yt), (xp2, yt))
    s.power(SYM_3V3, (xp1 + xp2) / 2, yt)
    # +3V3 to the header: down past SDA and SCL, which it crosses without joining
    s.wire((xp2, yt), (xv, yt), (xv, row(2)), pin("J2", 2))
    s.power(SYM_GND, *pin("J2", 1))
    s.text("J2 pin order = OLED module header:", xr + 14, row(4) + 0.4, 1.1)
    s.text("1 GND, 2 VCC, 3 SCL, 4 SDA", xr + 14, row(5) - 0.2, 1.1)

    # reset, boot and serial: labels here, the parts are in the PROGRAMMING block
    for n, name in ((3, "EN"), (25, "IO0"), (35, "TXD0"), (34, "RXD0")):
        x, y = pin("U4", n)
        s.wire((x, y), (x + P, y))
        s.label(name, x + P, y)
    # the status lamp at the rear edge: IO2, the firmware's "WiFi connected" light, drives one
    # colour as it drove the single light before; IO32 and IO33 are there for the other two
    x, y = pin("U4", 24)
    xr, xd = x + 19.05, x + 34.29
    s.place(SYM_RGB, "D1", "RGB", xd, y - 5.08, fields=[
        ("Reference", xd - 5.0, y - 8.9, "left bottom"), ("Value", xd - 0.6, y - 8.9, "left bottom")])
    for n, ref, value, yy, name in ((1, "R10", "1k", y - 5.08, "IO32"), (3, "R9", "220R", y, None),
                                    (4, "R11", "220R", y + 5.08, "IO33")):
        px, py = pin("D1", n)
        assert abs(py - yy) < 1e-6, (n, py, yy)
        s.horiz(SYM_R, ref, value, xr, yy, split=3.0)
        s.wire((xr + 3.81, yy), (px, py))
        if name:
            s.wire((xr - 7.62, yy), (xr - 3.81, yy))
            s.label(name, xr - 7.62, yy)
        else:
            s.wire((x, y), (xr - 3.81, yy))
    px, py = pin("D1", 2)
    s.wire((px, py), (px + 2.54, py), (px + 2.54, py + 3.81))
    s.power(SYM_GND, px + 2.54, py + 3.81)
    for n, name in ((8, "IO32"), (9, "IO33")):
        px, py = pin("U4", n)
        s.wire((px, py), (px + P, py))
        s.label(name, px + P, py)

    # ---------------- antenna: from J5 to the jack at the rear edge
    xu, xs, ya = 238.76, 264.16, 99.06
    s.text("ANTENNA", 233.68, 84.6, 1.5, bold=True)
    s.text("A U.FL to U.FL cable joins the", 233.68, 88.0, 1.1)
    s.text("connector on top of U4 to J5.", 233.68, 89.9, 1.1)
    s.place(SYM_UFL, "J5", "U.FL", xu, ya, fields=[
        ("Reference", xu - 2.3, ya - 5.6, None), ("Value", xu - 2.3, ya - 3.4, None)])
    s.place(SYM_SMA, "J4", "RP-SMA", xs, ya, fields=[
        ("Reference", xs + 2.3, ya - 5.6, None), ("Value", xs + 2.3, ya - 3.4, None)])
    s.wire(pin("J5", 1), pin("J4", 1))
    s.label("ANT", xu + 7.62, ya)
    for ref in ("J5", "J4"):
        x, y = pin(ref, 2)
        s.wire((x, y), (x, y + 2.54))
        s.power(SYM_GND, x, y + 2.54)

    # ---------------- power
    y5, yg, yc = 134.62, 154.94, 144.78
    s.text("POWER", 15.24, 124.5, 1.5, bold=True)
    s.power(SYM_5V, 20.32, y5)
    s.power(SYM_GND, 20.32, yg)
    s.power(SYM_FLAG, 29.21, y5)
    s.power(SYM_FLAG, 29.21, yg)
    s.wire((20.32, y5), (92.71, y5))
    s.wire((20.32, yg), (135.89, yg))
    caps = [(39.37, SYM_C, "C3", "100n", "at U1"), (49.53, SYM_C, "C4", "100n", "at U2"),
            (74.93, SYM_CP, "C6", "470u", "bulk"), (85.09, SYM_C, "C10", "100n", "at U5"),
            (115.57, SYM_CP, "C7", "100u", "at U5"), (125.73, SYM_C, "C8", "100n", "at U4"),
            (135.89, SYM_C, "C5", "100n", "at U3")]
    for x, sym, ref, value, where in caps:
        s.vert(sym, ref, value, x, yc)
        s.wire((x, y5), (x, yc - 3.81))
        s.wire((x, yc + 3.81), (x, yg))
        s.text(where, x + 2.3, yc + 2.7, 1.0)
    s.place(SYM_U2, "U2", "74HCT125", 62.23, yc, unit=5, fields=[("Reference", 66.8, yc, "left")])
    s.wire((62.23, y5), pin("U2", 14))
    s.wire(pin("U2", 7), (62.23, yg))
    s.place(SYM_U5, "U5", "LD1117V33", 100.33, y5, fields=[
        ("Reference", 95.25, y5 - 6.0, "left bottom"), ("Value", 95.25, y5 - 3.6, "left bottom")])
    assert pin("U5", 3) == key(92.71, y5)
    s.wire(pin("U5", 1), (100.33, yg))
    s.wire(pin("U5", 2), (143.51, y5))
    s.power(SYM_3V3, 143.51, y5)

    # ---------------- unused gates of U2
    s.text("UNUSED GATES", 147.32, 124.5, 1.5, bold=True)
    gy, rail = 137.16, 147.32
    for unit, gx in ((2, 160.02), (3, 182.88), (4, 205.74)):
        s.place(SYM_U2, "U2", "74HCT125", gx, gy, unit=unit, fields=[("Reference", gx + 1.2, gy - 3.6, "left")])
        oe, a, y = {2: (4, 5, 6), 3: (10, 9, 8), 4: (13, 12, 11)}[unit]
        x = pin("U2", a)[0]
        s.wire(pin("U2", a), (x - P, gy))
        s.power(SYM_GND, x - P, gy)
        s.wire(pin("U2", oe), (gx, rail))
        s.nc(pin("U2", y))
    s.wire((160.02, rail), (218.44, rail), (218.44, rail - 3.81))
    s.power(SYM_5V, 218.44, rail - 3.81)

    # ---------------- programming: reset and boot buttons, J3, bench power jumper
    s.text("PROGRAMMING (bench)", 15.24, 167.0, 1.5, bold=True)
    ya, yb, yc2 = 175.26, 177.8, 180.34
    ys, ygnd = 184.15, 190.5
    s.label("EN", 17.78, yb)
    s.wire((17.78, yb), (33.02, yb), (33.02, ys - 5.08))
    s.wire((25.4, yb), (25.4, ys - 3.81))
    s.vert(SYM_C, "C9", "1u", 25.4, ys, side="left")
    s.wire((25.4, ys + 3.81), (25.4, ygnd))
    s.place(SYM_SW, "SW1", "RESET", 33.02, ys, rot=90, fields=[
        ("Reference", 37.6, ys - 1.2, None), ("Value", 38.4, ys + 1.3, None)])
    s.wire((33.02, ys + 5.08), (33.02, ygnd))
    s.label("IO0", 43.18, yb)
    s.wire((43.18, yb), (50.8, yb), (50.8, ys - 5.08))
    s.place(SYM_SW, "SW2", "BOOT", 50.8, ys, rot=90, fields=[
        ("Reference", 55.4, ys - 1.2, None), ("Value", 55.8, ys + 1.3, None)])
    s.wire((50.8, ys + 5.08), (50.8, ygnd))
    s.wire((25.4, ygnd), (50.8, ygnd))
    s.power(SYM_GND, 41.91, ygnd)

    xj = 78.74
    s.place(SYM_J3, "J3", "PROG", xj, ya, fields=[
        ("Reference", xj + PL, ya - P - 3.3, "left bottom"), ("Value", xj + PL + 5.5, ya - P - 3.3, "left bottom")])
    for n, name in ((1, "EN"), (3, "TXD0")):
        x, y = pin("J3", n)
        s.wire((x, y), (x - P, y))
        s.label(name, x - P, y, left=True)
    x, y = pin("J3", 5)
    s.wire((x, y), (x - 3.81, y))
    s.horiz(SYM_R, "R8", "1k", x - 7.62, y, below=True, split=2.2)
    s.wire((x - 11.43, y), (x - 13.97, y))
    s.label("RXD0", x - 13.97, y, left=True)
    x, y = pin("J3", 2)
    s.wire((x, y), (x + 5.08, y))
    s.place(SYM_JP, "JP1", "BENCH PWR", x + 8.89, y, fields=[
        ("Reference", x + 8.89, y - 5.0, None), ("Value", x + 8.89, y - 2.9, None)])
    s.wire((x + 12.7, y), (x + 22.86, y))
    s.power(SYM_5V, x + 22.86, y)
    x, y = pin("J3", 4)
    s.wire((x, y), (x + 12.7, y))
    s.power(SYM_GND, x + 12.7, y)
    x, y = pin("J3", 6)
    s.wire((x, y), (x + P, y))
    s.label("IO0", x + P, y)

    # ---------------- RN1: six 10k pull-ups to +3V3
    s.text("PULL-UPS", 127.0, 167.0, 1.5, bold=True)
    xn = 149.86
    s.place(SYM_RN, "RN1", "6x 10k", xn, 175.26, fields=[
        ("Reference", xn + 15.5, 180.0, "left"), ("Value", xn + 15.5, 182.5, "left")])
    s.power(SYM_3V3, *pin("RN1", 1))
    for n, name in ((2, "SIN"), (3, "~{CTS}"), (4, "~{DCD}"), (5, "~{RI}"), (6, "EN"), (7, "IO0")):
        x, y = pin("RN1", n)
        s.wire((x, y), (x - P, y))
        s.label(name, x - P, y, left=True)

    # ---------------- notes
    s.text("NOTES", 227.33, 116.84, 1.5, bold=True)
    s.text("\n".join(NOTES), 227.33, 120.34, 1.0)
    return s


NOTES = [
    "1. U1 sits in a through-hole PLCC-44 socket.",
    "    Pins 1, 12, 23 and 34 are not connected.",
    "2. U3 is powered from +3V3, never +5V. It brings",
    "    U1's 5 V outputs down to 3.3 V for U4.",
    "3. Slot pins 14 (BUSRDY-) and 49 (IOEN-) stay",
    "    open, as on the original modem.",
    "4. U4: use a version without PSRAM (-N4, -N8 or",
    "    -N16). On the -R2 versions IO16 is not free.",
    "    Pads 17-22 and 32 are not connected. Pad 39",
    "    is the ground pad under the module. IO12 must",
    "    be low at power-up, so it stays open.",
    "5. U5: the tab is the 3.3 V output, not ground.",
    "    C7 must be electrolytic or tantalum, 10 uF",
    "    or more; U5 is not stable on a ceramic alone.",
    "6. J3 is for flashing on the bench, 3.3 V logic",
    "    only. TXD and RXD are named from U4's side:",
    "    TXD is U4's output. Hold BOOT and tap RESET",
    "    for download mode. Fit JP1 only with the card",
    "    out of the machine: it feeds the programmer's",
    "    5 V to +5V.",
    "7. RN1 holds U1's inputs inactive while U4 is",
    "    in reset. D1 is a four-lead RGB lamp, common",
    "    cathode on pin 2, lying on the card with its",
    "    leads bent, its tip at the rear edge. The colour",
    "    on pin 3 lights while WiFi is connected (IO2).",
    "8. R1, C1, C2 are the PLAN.md values. The",
    "    breadboard runs with 100 nF in series only.",
    "9. J4: right-angle through-hole RP-SMA jack of",
    "    the plain kind, not the long bulkhead kind:",
    "    Amphenol RF 132136RP or TE/Linx",
    "    CONREVSMA002. Its shell is card ground.",
]


# -------------------------------------------------------------- output
def run(*cmd):
    return subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True)


def main():
    sch = os.path.join(HERE, NAME + ".kicad_sch")
    lib = os.path.join(HERE, NAME + ".kicad_sym")
    with open(lib, "w") as f:
        f.write("(kicad_symbol_lib (version 20241209) (generator \"kicad_symbol_editor\") (generator_version \"9.0\")\n")
        f.write("\n".join(s.sexpr() for s in SYMBOLS))
        f.write("\n)\n")
    with open(sch, "w") as f:
        f.write(build().sexpr())
    with open(os.path.join(HERE, "sym-lib-table"), "w") as f:
        f.write("(sym_lib_table\n  (version 7)\n  (lib (name \"%s\")(type \"KiCad\")(uri \"${KIPRJMOD}/%s.kicad_sym\")"
                "(options \"\")(descr \"Symbols for the WiFi modem card\"))\n)\n" % (LIB, NAME))
    with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
        f.write("(fp_lib_table\n  (version 7)\n  (lib (name \"%s\")(type \"KiCad\")(uri \"${KIPRJMOD}/%s.pretty\")"
                "(options \"\")(descr \"Footprints for the WiFi modem card\"))\n)\n" % (LIB, NAME))
    pro = os.path.join(HERE, NAME + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w") as f:
            f.write('{\n  "meta": { "filename": "%s.kicad_pro", "version": 3 }\n}\n' % NAME)
    print("wrote", os.path.relpath(sch), "and", os.path.relpath(lib))

    if not shutil.which("kicad-cli"):
        print("kicad-cli not found: skipped the checks and exports")
        return 0
    for cmd in (("kicad-cli", "sym", "upgrade", lib), ("kicad-cli", "sch", "upgrade", sch)):
        r = run(*cmd)
        if r.returncode:
            print(r.stdout)
            return 1
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "erc.rpt")
        r = run("kicad-cli", "sch", "erc", "--severity-all", "--exit-code-violations", "-o", report, sch)
        if r.returncode == 0:
            print("ERC: clean")
        else:
            ok = False
            print("ERC: violations")
            print(open(report).read() if os.path.exists(report) else r.stdout)
        net = os.path.join(tmp, NAME + ".net")
        r = run("kicad-cli", "sch", "export", "netlist", "-o", net, sch)
        if r.returncode:
            print(r.stdout)
            return 1
        sys.dont_write_bytecode = True
        import check_netlist
        ok = check_netlist.check(net) and ok
    r = run("kicad-cli", "sch", "export", "pdf", "-o", NAME + ".pdf", sch)
    if r.returncode:
        print(r.stdout)
        return 1
    made = NAME + ".pdf"
    if shutil.which("pdftoppm"):
        run("pdftoppm", "-png", "-r", "200", "-singlefile", NAME + ".pdf", NAME)
        made += " and " + NAME + ".png"
    print("exported", made)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
