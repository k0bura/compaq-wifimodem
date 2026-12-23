#!/usr/bin/python3
"""Generate the circuit board of the WiFi modem card (KiCad 10, pcbnew API).

Run with the system Python, which has the pcbnew module:

    /usr/bin/python3 gen_board.py [--no-route] [--boxes] [--all] [--fab]

Reads   wifimodem-card.kicad_sch    the netlist and each part's footprint
                                    (run gen_schematic.py first)
Writes  wifimodem-card.pretty/      the footprint library
        fp-lib-table                points KiCad at it
        wifimodem-card.kicad_pcb    the board
        wifimodem-card.kicad_pro    project file holding the design rules
        wifimodem-card-top.png      pictures of the bare board
        wifimodem-card-bottom.png
        wifimodem-card-1to1.pdf     outline, holes and parts at full size
                                    with the measured dimensions written
                                    out, to print and lay the modem on
        fab/ and                    Gerber and drill files for a board
        wifimodem-card-gerbers.zip  maker, with --fab only

--no-route stops after placing the parts (with --boxes it lists each
part's courtyard); --all lists every finding of the rule check.

and runs KiCad's design rule check, with the comparison against the
schematic, on what it wrote.

THE BOARD
It replaces the Compaq modem in the Enhanced Options Slot, so its outline,
its three mounting points and the place of the slot receptacle are the
modem's. Those were measured from photos of the modem beside a ruler
(2026-12-21) and are good to about half a millimetre: every one of them
is a constant under MEASURED below. The user laid the modem on a
full-size print and found them good (2026-12-22).

At the rear end, where the modem has its two telephone jacks, are an
antenna jack (J4) in the place of one and a status lamp (D1) in the place
of the other. The modem's jacks end about level with the board's rear
edge, and the outside of the machine's back, where a sliding door covers
the openings, is only about 5 mm beyond them. So J4 and D1 sit on the
board, set back until the jack's barrel and the lamp's tip end where the
telephone jacks' faces were, and the door can shut once the antenna is
unscrewed. The opening in the machine's back is 14 mm high and 25 mm
wide, and the user's antenna fills one jack's half of it, so J4 stands
exactly in the middle of that half, off the grid. The board is whole
under the barrel (a cut-out was there for a day): by the jack's drawings
an antenna up to 12.7 mm across clears the board. That place carries no
tracks and no parts, so a cut-out can still be filed.
Where the two jacks are: their front is 25 mm wide by the
user's calipers, and its end nearer the mating edge is where two photos
taken from the rear put it, which the user checked against the modem
(2026-12-23). The photos had the front 1 mm wider at its other end.

The drawing is the board seen from its component side with the mating
edge at the bottom, as gen_breakout.py draws the breakout: slot pins 1
and 2 at the left, even pins in the row nearer the edge. In the machine
that edge points down, the right-hand end points to the rear where the
modem's telephone jacks were, the component side faces the outer wall
and the solder side faces the shield and the card cage. Every part is on
the component side, the receptacle's body too.

HOW IT IS MADE
Parts are placed by the table PLACE. Tracks are then found by the router
in this file, which works on a 0.635 mm lattice that the slot pins sit
on: one net after another, shortest first, taking out and redoing nets
that are in the way. The even slot pins cannot be reached that way (no
track fits between 1.27 mm pads), so their first stretch is drawn by
rule, through the strip between the pads and the board edge, as on the
breakout. Ground is routed as tracks and also poured on both sides.

Two layers, tracks 0.24 mm (power 0.5 mm, 0.2 mm in the edge strip),
0.2 mm clearance, vias 0.6/0.3 mm: within the rules of OSH Park's and
JLCPCB's two-layer services.

FOOTPRINT LIBRARY
wifimodem-card.pretty holds copies of the footprints used from KiCad's
library (CC-BY-SA 4.0 with KiCad's exception for designs; fetched from
gitlab.com/kicad/libraries/kicad-footprints, tag KICAD_TAG, when a file
is missing) and five written here: the slot receptacle, the mounting
hole, the lamp lying down, the ESP32 module with one large hole in its
ground pad in place of KiCad's twelve small vias, so that the pad can be
soldered from the back with an iron, and the antenna jack without the
piece of board edge that KiCad's footprint draws under its barrel.
"""
import heapq
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_netlist  # noqa: E402  (its s-expression reader)

NAME = "wifimodem-card"
LIB = NAME
LIBDIR = os.path.join(HERE, NAME + ".pretty")
SCH = os.path.join(HERE, NAME + ".kicad_sch")
OUT = os.path.join(HERE, NAME + ".kicad_pcb")
REV = "A"
DATE = "2026-12-23"
# The author's line, as the firmware has it (COPYRIGHT in wifimodem.ino)
AUTHOR = "(C) 2026 Jeff Mills"

# ------------------------------------------------------------- MEASURED
# From photos of the original modem with a ruler, 2026-12-21. See
# reference/Compaq_Enhanced_Options_Slot_Reference.md, "Board dimensions".
BOARD_W = 88.0          # along the slot connector: J1 end (left) to jack end (right, rear)
BOARD_H = 64.6          # mating edge (bottom) to the far edge (top)
CORNER_R = 1.0
SLOT_X1 = 9.525         # left edge to the column of slot pins 1 and 2 (0.375 in)
EDGE_TO_EVEN = 2.55     # mating edge to the even row; measured on the modem with calipers for the breakout
HOLES = {               # mounting points, from the top-left corner
    "H1": (4.1, 3.9),                           # far edge, J1 end: shield standoff
    "H2": (BOARD_W - 4.1, 3.9),                 # far edge, jack end: shield standoff
    "H3": (BOARD_W - 3.4, BOARD_H - 3.7),       # mating edge, jack end
}
HOLE_DRILL, HOLE_PAD = 3.2, 5.6     # clears M2.5, 4-40 and M3 screws
BODY_DEPTH = 5.0        # the receptacle's body, from the mating edge inward
BODY_OVER = 1.6         # and past the end pins
# The modem's two telephone jacks. Their front is JACKS_WIDE across by the user's calipers (2026-12-23).
# Its end nearer the mating edge, JACKS_Y[1], is from two photos taken from the rear, in which the
# board's rear edge shows on both sides of the jacks (2026-12-22), and the user found it right on a
# full-size print (2026-12-23). The photos gave 20.4 for the other end, 1 mm too far out. The top
# views cannot give any of this: the jacks are 12 mm tall and the camera was only 10 cm away.
JACKS_WIDE = 25.0
JACKS_Y = (46.4 - JACKS_WIDE, 46.4)     # the front of the two-jack block along the rear edge, from the far edge
JACKS_OVER = 0.5        # how far its face is past the rear edge: between 0 and 1.3 mm, from the same photos
CASE_BACK = 5.0         # from that face to the outside of the machine's back, where the sliding door is: the user's figure
OPENING = (25.0, 14.0)  # the one opening in the machine's back for both jacks, along the rear edge and in height:
                        # the user's figures (2026-12-23). The user's antenna fills one jack's half of it
JACK_A = JACKS_Y[0] + (JACKS_Y[1] - JACKS_Y[0]) / 4        # middle of the jack nearer the far edge: the antenna
JACK_B = JACKS_Y[1] - (JACKS_Y[1] - JACKS_Y[0]) / 4        # middle of the jack nearer the mating edge: the lamp
# The antenna jack J4, from its makers' drawings (read 2026-12-23): Amphenol RF 132136RP, drawing
# 132136RP.DWG rev B, and in brackets TE/Linx CONREVSMA002, rev D. The body is 7 mm square round the
# pin, on four legs 1.02 [1.00] mm square on a 5.08 [5.10] mm square, the pin 1.27 [1.25] mm thick:
# the drawing's holes for the Amphenol part, 1.7 and 1.5 mm, are the footprint's
JACK_END = 11.6         # from the jack's pin to the end of its barrel [11.7]
JACK_AXIS = 6.36        # the barrel's centre line over the board's top side [6.6]
JACK_TALL = 9.86        # the top of the jack's body over the board's top side [10.0]
JACK_LEGS = 3.94        # how far the legs and the pin reach under the body [3.9]
# Under J4's barrel the board is whole (the user, 2026-12-23; a cut-out was there from 2026-12-22):
# the user's antenna is screwed on by a plastic knuckle that fills one jack's half of the opening, so
# it is about UNDER_BARREL across, and by JACK_AXIS anything up to 12.7 mm across clears the board's
# top side. Should it touch after all, a cut-out can be filed: where it would be, from JACK_EDGE in
# front of the pin (1 mm in front of the jack's body, where KiCad's footprint draws a board edge) to
# the rear edge, the board carries no tracks and no parts
JACK_EDGE = 4.5
UNDER_BARREL = OPENING[0] / 2
# The lamp D1, lying down: from its first row of holes to its flange, and from there to its tip
LAMP_BASE, LAMP_LENGTH = 3.0, 8.6
LAMP_REACH = LAMP_BASE + LAMP_LENGTH

# ---------------------------------------------------------------- rules
P = 1.27                # slot pitch
G = P / 2               # router lattice
LAMP_BACK = 3 * P / 2   # the lamp's second row of holes, behind the first
SLOT_DRILL, SLOT_PAD = 0.65, 1.0    # as on the breakout, which the receptacle fits
CLEAR = 0.2
# Two signal tracks on neighbouring diagonals of the lattice are 0.449 mm apart,
# centre to centre: 0.24 mm wide leaves 0.209 mm between them.
W_SIG, W_PWR, W_SLOT = 0.24, 0.5, 0.2
W_RF = 1.2                  # the antenna track
RF_VIA = (0.9, 0.5)         # its one hole through the board: diameter, drill
VIA_D, VIA_DRILL = 0.6, 0.3
EDGE_CLEAR = 0.3
POWER_NETS = ("+5V", "+3V3", "GND")
LANE0, LANE_PITCH = 0.82, 0.40      # even-pin lanes: first lane below the even row, and their spacing

Y_EVEN = BOARD_H - EDGE_TO_EVEN
Y_ODD = Y_EVEN - P


def _phase(v):
    return v - G * math.floor(v / G + 1e-9)


X0, Y0 = _phase(SLOT_X1), _phase(Y_EVEN)        # lattice node (0, 0)
NX = int((BOARD_W - X0) / G + 1e-9) + 1
NY = int((BOARD_H - Y0) / G + 1e-9) + 1
# Where the board sits on KiCad's sheet: lattice nodes land on multiples of 0.635 mm
OX, OY = 101.6 - X0, 50.8 - Y0


def lx(i):
    return X0 + i * G


def ly(j):
    return Y0 + j * G


def node_at(x, y):
    return int(round((x - X0) / G)), int(round((y - Y0) / G))


I_SLOT, J_EVEN = node_at(SLOT_X1, Y_EVEN)
J_ODD = J_EVEN - 2


def snap(x, y):
    """Nearest point of the 1.27 mm grid the slot pins are on."""
    i = I_SLOT + 2 * int(round((x - SLOT_X1) / P))
    j = J_EVEN + 2 * int(round((y - Y_EVEN) / P))
    return lx(i), ly(j)


# Placed on the router's own lattice, which is twice as fine as that grid, in x or in y: D1, to be as
# near the middle of the telephone jack it replaces as the lattice allows; C8, between R1 and J5; R10
# and R11, between R4 and H3 and the rear edge
HALF_STEP = {"D1": "y", "C8": "x", "R10": "y", "R11": "xy"}
# Placed exactly where PLACE says, on no grid, in y: J4, because the antenna fits the opening only
# with the barrel in the middle of its half. Its legs are 0.11 mm from lattice points, which the
# router reaches, and the antenna's track is drawn by rule
OFF_GRID = {"J4": "y"}


def slot_xy(n):
    return SLOT_X1 + P * ((n - 1) // 2), (Y_ODD if n % 2 else Y_EVEN)


def placed(ref):
    """Where PLACE puts a part's origin, on the grid."""
    x, y, turn = PLACE[ref]
    i, j = node_at(x, y)
    sx, sy = snap(x, y)
    half, free = HALF_STEP.get(ref, ""), OFF_GRID.get(ref, "")
    return ((x if "x" in free else lx(i) if "x" in half else sx),
            (y if "y" in free else ly(j) if "y" in half else sy), turn)


def under_barrel():
    """The place under J4's barrel that is kept free: x where it begins, y of its two sides."""
    x, y, turn = placed("J4")
    return x + JACK_EDGE, y - UNDER_BARREL / 2, y + UNDER_BARREL / 2


# ------------------------------------------------------------ placement
# Reference: (x, y, turn). x, y: where the footprint's origin goes, in mm
# from the board's top-left corner, moved to the nearest point of the slot
# pins' 1.27 mm grid. The origin is pin 1, except for U4 (its centre).
# turn: degrees anticlockwise.
PLACE = {
    # the UART above the slot, its data pins at the lower left; the interrupt gate above it
    "U1": (12.1, 40.5, 90),
    "C3": (3.8, 42.4, 90),
    "U2": (12.1, 26.5, 90),
    "C4": (12.1, 15.1, 0),
    # 5 V to 3.3 V
    "U3": (36.2, 27.8, 0),
    "C5": (43.8, 24.0, 180),
    # the module, its antenna end toward the rear
    "U4": (61.6, 33.0, 270),
    # the antenna jack in the place of the telephone jack nearer the far edge, exactly on that jack's
    # centre line (OFF_GRID), its barrel pointing to the rear and ending where the telephone jack's
    # face was. J5 beside it takes the cable from the module's own connector
    "J4": (BOARD_W + JACKS_OVER - JACK_END, JACK_A, 270),
    "J5": (BOARD_W + JACKS_OVER - JACK_END, 17.6, 90),
    # the status lamp in the other telephone jack's place, lying on the board, its tip at the same line.
    # That jack's centre line falls midway between two lattice points: the lamp takes the one nearer
    # the mating edge (0.3 mm off), which leaves room for R9 between the lamp and the antenna's knuckle
    "D1": (BOARD_W + JACKS_OVER - LAMP_REACH, JACK_B - 1.5 * P + 0.3, 0),
    "R9": (73.03, 35.38, 0),
    "R10": (83.2, 48.7, 270),
    "R11": (86.36, 48.7, 270),
    # 3.3 V supply above it, lying flat
    "U5": (78.74, 12.7, 90),
    "C10": (73.6, 2.4, 0),
    "C7": (83.2, 15.0, 0),
    "C8": (72.39, 21.41, 90),
    "C6": (36.8, 10.2, 0),
    # display: the plug lies over the board above J2, toward the far edge. R3 and R2 on the way to it,
    # the two pull-ups R5 and R4 at the module's pins
    "J2": (47.6, 19.05, 90),
    "R3": (48.9, 31.75, 90),
    "R2": (48.9, 41.9, 90),
    "R5": (74.3, 45.54, 180),
    "R4": (84.46, 45.54, 180),
    # speaker: R1 at the module, C1 and C2 on the way to the slot
    "R1": (59.06, 19.05, 0),
    "C2": (43.8, 55.7, 0),
    "C1": (43.8, 59.5, 0),
    # pull-ups
    "RN1": (47.6, 46.4, 0),
    # programming
    "SW2": (52.7, 50.2, 0),
    "SW1": (62.9, 50.2, 0),
    "C9": (52.7, 59.7, 0),
    "R8": (62.9, 59.7, 0),
    "J3": (74.3, 50.8, 0),
    "JP1": (78.1, 59.6, 0),
}

# ------------------------------------------------------ footprint library
KICAD_TAG = "10.0.0"
KICAD_URL = "https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/%s/%s.pretty/%s.kicad_mod"
STOCK = {
    "PLCC-44_THT-Socket": "Package_LCC",        # the source of PLCC-44_THT-Socket_Hole1.0mm
    "DIP-14_W7.62mm_Socket": "Package_DIP",
    "DIP-20_W7.62mm_Socket": "Package_DIP",
    "ESP32-WROOM-32UE": "RF_Module",            # the source of ESP32-WROOM-32UE_SolderHole
    "TO-220-3_Horizontal_TabDown": "Package_TO_SOT_THT",
    "PinHeader_1x04_P2.54mm_Horizontal": "Connector_PinHeader_2.54mm",
    "PinHeader_2x03_P2.54mm_Vertical": "Connector_PinHeader_2.54mm",
    "PinHeader_1x02_P2.54mm_Vertical": "Connector_PinHeader_2.54mm",
    "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal": "Resistor_THT",
    "R_Array_SIP7": "Resistor_THT",
    "C_Disc_D5.0mm_W2.5mm_P5.00mm": "Capacitor_THT",
    "CP_Radial_D10.0mm_P5.00mm": "Capacitor_THT",
    "CP_Radial_D6.3mm_P2.50mm": "Capacitor_THT",
    "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal": "Resistor_THT",
    "SMA_Amphenol_901-143_Horizontal": "Connector_Coaxial",     # the source of SMA_Amphenol_901-143_Horizontal_NoEdge
    "U.FL_Hirose_U.FL-R-SMT-1_Vertical": "Connector_Coaxial",
    "SW_PUSH_6mm": "Button_Switch_THT",
}
SLOT_FP = "EOS_Receptacle_2x25_P1.27mm"
MODULE_FP = "ESP32-WROOM-32UE_SolderHole"
HOLE_FP = "MountingHole_3.2mm_Pad_5.6mm"
LAMP_FP = "LED_D5.0mm-4_RGB_BentLeads"
JACK_STOCK = "SMA_Amphenol_901-143_Horizontal"
JACK_FP = JACK_STOCK + "_NoEdge"
SOCKET_STOCK = "PLCC-44_THT-Socket"
SOCKET_FP = SOCKET_STOCK + "_Hole1.0mm"
SOCKET_HOLE = 1.0           # Amphenol FCI's drawing 54020 rev K, for the 54020-44030LF: 1.00 +0.10 -0.00
EPAD = (-1.5, -1.07)        # centre of the module's ground pad, in the footprint
EPAD_HOLE, EPAD_RING = 1.6, 2.6


def n2(v):
    s = ("%.4f" % (v + 0.0)).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _fp_line(layer, x1, y1, x2, y2, w):
    return '\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))' % (
        n2(x1), n2(y1), n2(x2), n2(y2), n2(w), layer)


def _fp_rect(layer, x1, y1, x2, y2, w):
    return '\t(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))' % (
        n2(x1), n2(y1), n2(x2), n2(y2), n2(w), layer)


def _fp_head(name, descr, ref_at, val_at, attr="through_hole"):
    return [
        '(footprint "%s"' % name,
        '\t(version 20241229)', '\t(generator "gen_board.py")', '\t(layer "F.Cu")',
        '\t(descr "%s")' % descr,
        '\t(property "Reference" "REF**" (at %s %s 0) (layer "F.SilkS") '
        '(effects (font (size 1 1) (thickness 0.15))))' % (n2(ref_at[0]), n2(ref_at[1])),
        '\t(property "Value" "%s" (at %s %s 0) (layer "F.Fab") '
        '(effects (font (size 1 1) (thickness 0.15))))' % (name, n2(val_at[0]), n2(val_at[1])),
        '\t(attr %s)' % attr,
    ]


def slot_footprint():
    """The slot receptacle. Origin: pin 1. Pin 2 is 1.27 mm below it (toward
    the mating edge); the columns run to the right."""
    edge = P + EDGE_TO_EVEN                 # origin to the mating edge
    x1, x2 = -BODY_OVER, 24 * P + BODY_OVER
    y1 = edge - BODY_DEPTH
    out = _fp_head(SLOT_FP, "Compaq Enhanced Options Slot receptacle, 2x25, 1.27 mm, right angle, "
                   "body on the component side, mating face at the board edge", (-3.2, 0), (12 * P, y1 - 1.2))
    out.append(_fp_rect("F.Fab", x1, y1, x2, edge, 0.1))
    out.append(_fp_rect("F.CrtYd", x1 - 0.25, y1 - 0.25, x2 + 0.25, edge, 0.05))
    # silkscreen: the body's back edge and ends, clear of the pads
    out.append(_fp_line("F.SilkS", x1, y1 - 0.12, x2, y1 - 0.12, 0.12))
    out.append(_fp_line("F.SilkS", x1 - 0.12, y1 - 0.12, x1 - 0.12, edge - 0.6, 0.12))
    out.append(_fp_line("F.SilkS", x2 + 0.12, y1 - 0.12, x2 + 0.12, edge - 0.6, 0.12))
    for n in range(1, 51):
        x, y = P * ((n - 1) // 2), (0 if n % 2 else P)
        out.append('\t(pad "%d" thru_hole %s (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))' % (
            n, "rect" if n == 1 else "circle", n2(x), n2(y), n2(SLOT_PAD), n2(SLOT_PAD), n2(SLOT_DRILL)))
    out.append(")")
    return "\n".join(out) + "\n"


def hole_footprint():
    r = HOLE_PAD / 2
    out = _fp_head(HOLE_FP, "Mounting point: plated hole in a round pad", (0, -r - 1), (0, r + 1),
                   attr="through_hole board_only exclude_from_pos_files exclude_from_bom")
    out.append('\t(fp_circle (center 0 0) (end %s 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))'
               % n2(r + 0.25))
    out.append('\t(fp_circle (center 0 0) (end %s 0) (stroke (width 0.05) (type solid)) (fill no) (layer "B.CrtYd"))'
               % n2(r + 0.25))
    out.append('\t(pad "1" thru_hole circle (at 0 0) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask") '
               '(zone_connect 2))' % (n2(HOLE_PAD), n2(HOLE_PAD), n2(HOLE_DRILL)))
    out.append(")")
    return "\n".join(out) + "\n"



def lamp_footprint():
    """A 5 mm lamp with four leads in a row at 1.27 mm, lying down: the leads are
    bent a right angle and the lamp points along +x, toward the board edge.
    Origin: pin 1; the leads follow each other downward at 1.27 mm, as they
    leave the lamp. Pins 2 and 4 go down 1.9 mm behind pins 1 and 3: four holes
    in one row at 1.27 mm would leave too little pad between them."""
    mid, base, length = 1.5 * P, LAMP_BASE, LAMP_LENGTH
    out = _fp_head(LAMP_FP, "LED, 5 mm, four leads at 1.27 mm (RGB), lying down with its leads bent a right angle, "
                   "pointing to the board edge; holes in two rows", (-2.4, mid), (base + 4, mid + 4.2))
    for k in range(4):
        x = -LAMP_BACK if k % 2 else 0
        out.append(_fp_line("F.Fab", x, k * P, base, k * P, 0.1))
        out.append('\t(pad "%d" thru_hole %s (at %s %s) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask"))'
                   % (k + 1, "rect" if k == 0 else "circle", n2(x), n2(k * P)))
    out.append(_fp_rect("F.Fab", base, mid - 2.95, base + 1, mid + 2.95, 0.1))
    out.append(_fp_rect("F.Fab", base + 1, mid - 2.5, base + length, mid + 2.5, 0.1))
    out.append(_fp_rect("F.CrtYd", -LAMP_BACK - 1.05, -1.05, base + length + 0.25, 3 * P + 1.05, 0.05))
    out.append(_fp_line("F.SilkS", 1.1, -1.1, 1.7, -1.1, 0.12))
    out.append(_fp_line("F.SilkS", 1.1, 3 * P + 1.1, 1.7, 3 * P + 1.1, 0.12))
    out.append(")")
    return "\n".join(out) + "\n"


def _blocks(text):
    """Split a footprint file into its top-level items, each with the text before it."""
    depth, start, items = 0, None, []
    in_str = esc = False
    for k, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
            if depth == 2:
                start = k
        elif ch == ")":
            if depth == 2:
                items.append((start, k + 1))
            depth -= 1
    return items


def module_footprint(stock):
    """KiCad's ESP32-WROOM-32UE with the twelve 0.2 mm vias in the ground pad
    (too small for the cheap board services, and no help to a soldering iron)
    replaced by one hole to solder the pad through from the back."""
    out, last, dropped = [], 0, 0
    for a, b in _blocks(stock):
        item = stock[a:b]
        if item.startswith('(pad "39" thru_hole'):
            dropped += 1
            out.append(stock[last:a].rstrip(" \t"))
            out[-1] = out[-1][:-1] if out[-1].endswith("\n") else out[-1]
            last = b
    assert dropped == 12, dropped
    body = "".join(out) + stock[last:]
    body = body.replace('(footprint "ESP32-WROOM-32UE"', '(footprint "%s"' % MODULE_FP, 1)
    pad = ('\t(pad "39" thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))\n'
           % (n2(EPAD[0]), n2(EPAD[1]), n2(EPAD_RING), n2(EPAD_RING), n2(EPAD_HOLE)))
    k = body.rstrip().rfind(")")
    return body[:k] + pad + ")\n"


def jack_footprint(stock):
    """KiCad's footprint for the jack without its own board edge: it draws one in front of the body,
    for a jack that stands at the board's edge with its barrel past it. Here the board runs on under
    the barrel."""
    out, last, dropped = [], 0, 0
    for a, b in _blocks(stock):
        item = stock[a:b]
        if item.startswith("(fp_line") and '(layer "Edge.Cuts")' in item:
            m = re.search(r'\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)', item)
            assert m and float(m.group(2)) == float(m.group(4)) == -JACK_EDGE, item
            dropped += 1
            out.append(stock[last:a].rstrip(" \t"))
            out[-1] = out[-1][:-1] if out[-1].endswith("\n") else out[-1]
            last = b
    assert dropped == 1, dropped
    body = "".join(out) + stock[last:]
    assert body.count('(footprint "%s"' % JACK_STOCK) == 1
    return body.replace('(footprint "%s"' % JACK_STOCK, '(footprint "%s"' % JACK_FP, 1)


def socket_footprint(stock):
    """KiCad's footprint for the PLCC socket with the holes the socket's maker asks for: KiCad's are
    0.8 mm. The pads stay as they are, 1.42 mm, which leaves a ring of 0.21 mm round each hole."""
    assert stock.count("(drill 0.8)") == stock.count('(pad "') == 44
    body = stock.replace("(drill 0.8)", "(drill %s)" % n2(SOCKET_HOLE))
    assert body.count('(footprint "%s"' % SOCKET_STOCK) == 1
    return body.replace('(footprint "%s"' % SOCKET_STOCK, '(footprint "%s"' % SOCKET_FP, 1)


def ensure_library():
    os.makedirs(LIBDIR, exist_ok=True)
    for name, lib in sorted(STOCK.items()):
        path = os.path.join(LIBDIR, name + ".kicad_mod")
        if not os.path.exists(path):
            url = KICAD_URL % (KICAD_TAG, lib, name)
            print("fetching", url)
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            assert data.lstrip().startswith(b"(footprint"), url
            with open(path, "wb") as f:
                f.write(data)
    stock = open(os.path.join(LIBDIR, "ESP32-WROOM-32UE.kicad_mod")).read()
    jack = open(os.path.join(LIBDIR, JACK_STOCK + ".kicad_mod")).read()
    socket = open(os.path.join(LIBDIR, SOCKET_STOCK + ".kicad_mod")).read()
    for name, text in ((SLOT_FP, slot_footprint()), (HOLE_FP, hole_footprint()), (LAMP_FP, lamp_footprint()),
                       (MODULE_FP, module_footprint(stock)), (JACK_FP, jack_footprint(jack)),
                       (SOCKET_FP, socket_footprint(socket))):
        path = os.path.join(LIBDIR, name + ".kicad_mod")
        if not os.path.exists(path) or open(path).read() != text:
            with open(path, "w") as f:
                f.write(text)
    with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")'
                '(options "")(descr "Footprints for the WiFi modem card"))\n)\n' % (LIB, NAME))


# -------------------------------------------------------------- netlist
def run(*cmd):
    return subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True)


def read_netlist():
    """-> parts {ref: (value, footprint, path, description)}, nets {name: [(ref, pin), ...]}"""
    with tempfile.TemporaryDirectory() as tmp:
        net = os.path.join(tmp, NAME + ".net")
        r = run("kicad-cli", "sch", "export", "netlist", "-o", net, SCH)
        if r.returncode:
            sys.exit(r.stdout)
        tree = check_netlist.parse(open(net).read())
    parts, nets = {}, {}
    for block in tree[1:]:
        if not isinstance(block, list):
            continue
        if block[0] == "components":
            for comp in block[1:]:
                d = {}
                for item in comp[1:]:
                    if isinstance(item, list) and len(item) >= 2 and isinstance(item[1], str):
                        d.setdefault(item[0], item[1])
                parts[d["ref"]] = (d.get("value", ""), d.get("footprint", ""), "/" + d["tstamps"],
                                   d.get("description", ""))
        elif block[0] == "nets":
            for net in block[1:]:
                name, nodes = None, []
                for item in net[1:]:
                    if item[0] == "name":
                        name = item[1]
                    elif item[0] == "node":
                        d = {k[0]: k[1] for k in item[1:]}
                        nodes.append((d["ref"], d["pin"]))
                nets[name] = nodes
    return parts, nets


# ---------------------------------------------------------------- board
F, B = pcbnew.F_Cu, pcbnew.B_Cu
LAYER = (F, B)


def pt(x, y):
    return VECTOR2I(FromMM(x + OX), FromMM(y + OY))


def mm(v):
    return ToMM(v.x) - OX, ToMM(v.y) - OY


class Card:
    def __init__(self):
        try:
            pcbnew.KIID.SeedGenerator(486)      # the same ids on every run
        except Exception:
            pass
        self.board = board = pcbnew.BOARD()
        board.SetCopperLayerCount(2)
        ds = board.GetDesignSettings()
        ds.m_TrackMinWidth = FromMM(0.15)
        ds.m_MinClearance = FromMM(0.15)
        ds.m_ViasMinSize = FromMM(0.5)
        ds.m_ViasMinAnnularWidth = FromMM(0.13)
        ds.m_CopperEdgeClearance = FromMM(EDGE_CLEAR)
        ds.m_MinThroughDrill = FromMM(0.3)
        ds.m_HoleToHoleMin = FromMM(0.25)
        ds.m_HoleClearance = FromMM(0.2)
        nc = ds.m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(FromMM(CLEAR))
        nc.SetTrackWidth(FromMM(W_SIG))
        nc.SetViaDiameter(FromMM(VIA_D))
        nc.SetViaDrill(FromMM(VIA_DRILL))
        tb = board.GetTitleBlock()
        tb.SetTitle("Compaq WiFi modem card")
        tb.SetDate(DATE)
        tb.SetRevision(REV)
        tb.SetComment(0, "For the Enhanced Options Slot of the Compaq Portable 486c")
        tb.SetComment(1, "Generated by gen_board.py - edit that, not this file")
        self.nets = {}          # name -> NETINFO_ITEM
        self.fps = {}           # ref -> FOOTPRINT

    def net(self, name):
        if name not in self.nets:
            item = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(item)
            self.nets[name] = item
        return self.nets[name]

    def place(self, ref, fpname, value, x, y, turn, path=None):
        fp = pcbnew.FootprintLoad(LIBDIR, fpname)
        assert fp is not None, fpname
        fp.SetFPID(pcbnew.LIB_ID(LIB, fpname))
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(turn)
        if path:
            fp.SetPath(pcbnew.KIID_PATH(path))
        self.board.Add(fp)
        self.fps[ref] = fp
        return fp

    def track(self, net, layer, width, points):
        for a, b in zip(points, points[1:]):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(pt(*a))
            t.SetEnd(pt(*b))
            t.SetWidth(FromMM(width))
            t.SetLayer(layer)
            t.SetNet(self.net(net))
            self.board.Add(t)

    def via(self, net, x, y, d=VIA_D, drill=VIA_DRILL):
        v = pcbnew.PCB_VIA(self.board)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(pt(x, y))
        v.SetLayerPair(F, B)
        try:
            v.SetWidth(F, FromMM(d))
        except TypeError:
            v.SetWidth(FromMM(d))
        v.SetDrill(FromMM(drill))
        v.SetNet(self.net(net))
        self.board.Add(v)

    def shape(self, layer, width=0.1):
        s = pcbnew.PCB_SHAPE(self.board)
        s.SetLayer(layer)
        s.SetWidth(FromMM(width))
        self.board.Add(s)
        return s

    def line(self, layer, a, b, width=0.1):
        s = self.shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a))
        s.SetEnd(pt(*b))

    def arc(self, layer, start, mid, end, width=0.1):
        s = self.shape(layer, width)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(pt(*start), pt(*mid), pt(*end))

    def text(self, s, x, y, layer=pcbnew.F_SilkS, size=1.0, angle=0, just="C", thick=None):
        t = pcbnew.PCB_TEXT(self.board)
        t.SetText(s)
        t.SetPosition(pt(x, y))
        t.SetLayer(layer)
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
        t.SetTextThickness(FromMM(thick or size * 0.15))
        t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        t.SetHorizJustify({"L": pcbnew.GR_TEXT_H_ALIGN_LEFT, "C": pcbnew.GR_TEXT_H_ALIGN_CENTER,
                           "R": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[just])
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        if layer in (pcbnew.B_SilkS, pcbnew.B_Fab):
            t.SetMirrored(True)
        self.board.Add(t)

    def dim(self, a, b, height, layer=pcbnew.Cmts_User):
        """A dimension from a to b, drawn `height` mm to one side, with the length written on it."""
        d = pcbnew.PCB_DIM_ALIGNED(self.board, pcbnew.PCB_DIM_ALIGNED_T)
        d.SetLayer(layer)
        d.SetStart(pt(*a))
        d.SetEnd(pt(*b))
        d.SetHeight(FromMM(height))
        d.SetUnitsMode(pcbnew.DIM_UNITS_MODE_MM)
        d.SetUnitsFormat(pcbnew.DIM_UNITS_FORMAT_NO_SUFFIX)
        d.SetPrecision(pcbnew.DIM_PRECISION_X_XXX)
        d.SetSuppressZeroes(True)
        d.SetTextSize(VECTOR2I(FromMM(1.2), FromMM(1.2)))
        d.SetTextThickness(FromMM(0.15))
        d.SetLineThickness(FromMM(0.1))
        d.SetArrowLength(FromMM(1.2))
        d.Update()
        self.board.Add(d)

    def outline(self):
        w, h, r = BOARD_W, BOARD_H, CORNER_R
        k = r * (1 - math.sqrt(0.5))
        e = pcbnew.Edge_Cuts
        self.line(e, (r, 0), (w - r, 0))
        self.line(e, (w, r), (w, h - r))
        self.line(e, (w - r, h), (r, h))
        self.line(e, (0, h - r), (0, r))
        self.arc(e, (0, r), (k, k), (r, 0))
        self.arc(e, (w - r, 0), (w - k, k), (w, r))
        self.arc(e, (w, h - r), (w - k, h - k), (w - r, h))
        self.arc(e, (r, h), (k, h - k), (0, h - r))

    def zone(self, net, layers, corners, priority=0, clearance=0.3, solid=False):
        z = pcbnew.ZONE(self.board)
        ls = pcbnew.LSET()
        for layer in layers:
            ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetNet(self.net(net))
        o = z.Outline()
        o.NewOutline()
        for x, y in corners:
            o.Append(FromMM(x + OX), FromMM(y + OY))
        z.SetLocalClearance(FromMM(clearance))
        z.SetMinThickness(FromMM(0.25))
        z.SetThermalReliefGap(FromMM(0.3))
        z.SetThermalReliefSpokeWidth(FromMM(0.5))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetAssignedPriority(priority)
        z.SetIsFilled(False)
        self.board.Add(z)
        return z

    def keepout(self, layers, corners, name):
        z = pcbnew.ZONE(self.board)
        ls = pcbnew.LSET()
        for layer in layers:
            ls.AddLayer(layer)
        z.SetLayerSet(ls)
        z.SetIsRuleArea(True)
        z.SetZoneName(name)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        o = z.Outline()
        o.NewOutline()
        for x, y in corners:
            o.Append(FromMM(x + OX), FromMM(y + OY))
        self.board.Add(z)
        return z


def off_lattice(x, y):
    i, j = node_at(x, y)
    return lx(i) - x, ly(j) - y


def module_pads(fp):
    """The module's edge pads: (pad, x, y, ux, uy), (ux, uy) pointing out of the module."""
    c = mm(fp.GetPosition())
    out = []
    for pad in fp.Pads():
        if pad.GetNumber() in ("", "39"):
            continue
        x, y = mm(pad.GetPosition())
        dx, dy = x - c[0], y - c[1]
        s = mm_size(pad)
        # a pad is longer across the module's edge than along it
        ang = math.radians(pad.GetOrientationDegrees())
        ax, ay = math.cos(ang), -math.sin(ang)          # the pad's long axis on the board
        if dx * ax + dy * ay < 0:
            ax, ay = -ax, -ay
        assert s[0] > s[1]
        out.append((pad, x, y, round(ax), round(ay)))
    return out


def mm_size(pad):
    s = pad.GetSize(F)
    return ToMM(s.x), ToMM(s.y)


def align_module(fp):
    """Move the module the fraction of a lattice step that puts every edge
    pad on a lattice line, so that a track can leave each pad straight."""
    sx = sy = None
    for pad, x, y, ux, uy in module_pads(fp):
        ex, ey = off_lattice(x, y)
        if ux:
            assert sy is None or abs(sy - ey) < 1e-4
            sy = ey
        else:
            assert sx is None or abs(sx - ex) < 1e-4
            sx = ex
    c = mm(fp.GetPosition())
    fp.SetPosition(pt(c[0] + (sx or 0), c[1] + (sy or 0)))


def courtyard(fp):
    fp.BuildCourtyardCaches()
    best = None
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        c = fp.GetCourtyard(layer)
        if c.OutlineCount():
            bb = c.BBox()
            box = (ToMM(bb.GetLeft()) - OX, ToMM(bb.GetTop()) - OY, ToMM(bb.GetRight()) - OX, ToMM(bb.GetBottom()) - OY)
            best = box if best is None else (min(best[0], box[0]), min(best[1], box[1]),
                                             max(best[2], box[2]), max(best[3], box[3]))
    return best


def report_overlaps(card, verbose="--boxes" in sys.argv):
    boxes = {ref: courtyard(fp) for ref, fp in card.fps.items()}
    if verbose:
        for ref, b in sorted(boxes.items()):
            print("  %-4s x %6.2f..%6.2f  y %6.2f..%6.2f" % (ref, b[0], b[2], b[1], b[3]))
    refs = sorted(boxes)
    for k, a in enumerate(refs):
        A = boxes[a]
        if A[0] < 0 or A[1] < 0 or (A[2] > BOARD_W and a not in ("J4", "D1")) or A[3] > BOARD_H + 0.05:
            print("off the board:", a, ["%.2f" % v for v in A])
        for b in refs[k + 1:]:
            Bx = boxes[b]
            ox = min(A[2], Bx[2]) - max(A[0], Bx[0])
            oy = min(A[3], Bx[3]) - max(A[1], Bx[1])
            if ox > 0.001 and oy > 0.001 and not ({a, b} <= set(HOLES) | {"U5", "C10"} and min(ox, oy) < 0.8):
                print("courtyards overlap: %s and %s by %.2f x %.2f mm" % (a, b, ox, oy))


# ---------------------------------------------------------------- router
# Geometry of what is on the board before routing starts ("fixed copper":
# pads, the tracks drawn by rule, areas kept free), and a search for tracks
# on the lattice around it.
def _pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    if d2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / d2
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _seg_seg(ax, ay, bx, by, cx, cy, dx, dy):
    """Distance between segments a-b and c-d; 0 if they cross."""
    d1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    d2 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax)
    d3 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx)
    d4 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(_pt_seg(ax, ay, cx, cy, dx, dy), _pt_seg(bx, by, cx, cy, dx, dy),
               _pt_seg(cx, cy, ax, ay, bx, by), _pt_seg(dx, dy, ax, ay, bx, by))


class Fixed:
    """A piece of fixed copper, or an area to stay out of (net 0)."""
    __slots__ = ("net", "mask", "seg", "r", "poly", "pad", "box")

    def __init__(self, net, mask, seg=None, r=0.0, poly=None, pad=False):
        self.net, self.mask, self.seg, self.r, self.poly, self.pad = net, mask, seg, r, poly, pad
        if poly:
            xs, ys = [q[0] for q in poly], [q[1] for q in poly]
            self.box = (min(xs), min(ys), max(xs), max(ys))
        else:
            self.box = (min(seg[0], seg[2]) - r, min(seg[1], seg[3]) - r,
                        max(seg[0], seg[2]) + r, max(seg[1], seg[3]) + r)

    def dist(self, x1, y1, x2, y2):
        """Distance from this copper to the centre line x1,y1 - x2,y2."""
        if self.poly is None:
            a = self.seg
            return max(0.0, _seg_seg(x1, y1, x2, y2, a[0], a[1], a[2], a[3]) - self.r)
        poly = self.poly
        inside = False
        best = 1e9
        k = len(poly) - 1
        for m in range(len(poly)):
            ax, ay = poly[k]
            bx, by = poly[m]
            if (ay > y1) != (by > y1) and x1 < (bx - ax) * (y1 - ay) / (by - ay) + ax:
                inside = not inside
            d = _seg_seg(x1, y1, x2, y2, ax, ay, bx, by)
            if d < best:
                best = d
            k = m
        return 0.0 if inside else best


def edge_distance(x, y):
    d = min(x, y, BOARD_W - x, BOARD_H - y)
    r = CORNER_R
    cx = r if x < r else (BOARD_W - r if x > BOARD_W - r else None)
    cy = r if y < r else (BOARD_H - r if y > BOARD_H - r else None)
    if cx is not None and cy is not None:
        d = r - math.hypot(x - cx, y - cy)
    return d


BUCKET = 1.27
REACH = 1.6             # more than a lattice diagonal plus the widest clearance
MARGIN = 0.005          # kept beyond the clearance, against rounding
VIA_R = VIA_D / 2
STEPS = ((1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14))
VIA_COST = 100
RIP_COST = 500


def _turns():
    """Cost of going from one step direction to another: nothing for straight
    on, a little for 45 degrees, more for a right angle; no sharper turns."""
    table = []
    for ax, ay, _ in STEPS:
        row = []
        for bx, by, _ in STEPS:
            dot = (ax * bx + ay * by) / math.hypot(ax, ay) / math.hypot(bx, by)
            row.append(0 if dot > 0.9 else 3 if dot > 0.5 else 7 if dot > -0.1 else -1)
        table.append(row)
    return table


TURN = _turns()


class Router:
    """Tracks run from lattice node to lattice node, straight or at 45 degrees.
    On the lattice two tracks of different nets are far enough apart when
    they share no node and do not cross; the wider power tracks and the vias
    ("fat" nodes) also need the diagonals beside them free and no other fat
    node next to them. Against fixed copper every step is measured."""

    def __init__(self, power):
        self.nn = NX * NY
        self.ids, self.names = {}, [None]
        self.power = set()
        self.power_names = power
        self.fixed, self.cells = [], {}
        self.terms = {}             # net -> [(x, y, [states])]
        self.joins = {}             # net -> nodes where a pad joins both layers
        self.paths = {}             # net -> [path], a path being a list of states
        self.rips = {}
        self.segmemo, self.viamemo = {}, {}
        self.inboard = [edge_distance(lx(n % NX), ly(n // NX)) >= EDGE_CLEAR + W_PWR / 2 + 0.05
                        for n in range(self.nn)]
        self._clear()

    def _clear(self):
        self.occ = ([0] * self.nn, [0] * self.nn)
        self.fat = ([0] * self.nn, [0] * self.nn)
        self.diag = ({}, {})

    def net(self, name):
        if name not in self.ids:
            self.ids[name] = len(self.names)
            self.names.append(name)
            if name in self.power_names:
                self.power.add(self.ids[name])
        return self.ids[name]

    # ---- fixed copper
    def add(self, f):
        self.fixed.append(f)
        b = f.box
        for cx in range(int((b[0] - REACH) // BUCKET), int((b[2] + REACH) // BUCKET) + 1):
            for cy in range(int((b[1] - REACH) // BUCKET), int((b[3] + REACH) // BUCKET) + 1):
                self.cells.setdefault((cx, cy), []).append(f)

    def add_track(self, net, layer, width, points):
        for a, b in zip(points, points[1:]):
            self.add(Fixed(net, 1 << layer, seg=(a[0], a[1], b[0], b[1]), r=width / 2))

    def seg_owner(self, layer, i, j, di, dj, fat):
        """Who may run a track along this lattice step: 0 anyone, -1 no one, else only that net."""
        if di < 0 or (di == 0 and dj < 0):
            i, j, di, dj = i + di, j + dj, -di, -dj
        key = (((j * NX + i) * 2 + layer) * 2 + fat) * 4 + (0 if dj == 0 else 1 if di == 0 else 2 if dj > 0 else 3)
        hit = self.segmemo.get(key)
        if hit is not None:
            return hit
        x1, y1, x2, y2 = lx(i), ly(j), lx(i + di), ly(j + dj)
        need = CLEAR + (W_PWR if fat else W_SIG) / 2 + MARGIN
        owner = 0
        for f in self.cells.get((int(x1 // BUCKET), int(y1 // BUCKET)), ()):
            if f.mask >> layer & 1 and f.dist(x1, y1, x2, y2) < need:
                if f.net == 0 or (owner and owner != f.net):
                    owner = -1
                    break
                owner = f.net
        self.segmemo[key] = owner
        return owner

    def via_owner(self, n):
        hit = self.viamemo.get(n)
        if hit is not None:
            return hit
        x, y = lx(n % NX), ly(n // NX)
        owner = 0
        for f in self.cells.get((int(x // BUCKET), int(y // BUCKET)), ()):
            if f.dist(x, y, x, y) < VIA_R + CLEAR + MARGIN:
                if f.net == 0 or f.pad or (owner and owner != f.net):
                    owner = -1
                    break
                owner = f.net
        self.viamemo[n] = owner
        return owner

    # ---- what is on the lattice
    def _fat_clash(self, net, layer, i, j, bad):
        fat, dg = self.fat[layer], self.diag[layer]
        n = j * NX + i
        for m in (n - 1, n + 1, n - NX, n + NX):
            if 0 <= m < self.nn:
                v = fat[m]
                if v and v != net:
                    bad.add(v)
        # in each of the four squares around the node, the diagonal that does not end on it
        for key in ((i - 1, j - 1, 1), (i, j - 1, 0), (i - 1, j, 0), (i, j, 1)):
            v = dg.get(key)
            if v and v != net:
                bad.add(v)

    def step_clash(self, net, fat, layer, i, j, di, dj):
        """Nets in the way of a track step."""
        bad = set()
        v = self.occ[layer][(j + dj) * NX + i + di]
        if v and v != net:
            bad.add(v)
        if di and dj:
            ci, cj = (i if di > 0 else i - 1), (j if dj > 0 else j - 1)
            v = self.diag[layer].get((ci, cj, 1 if di == dj else 0))     # the other diagonal of the square
            if v and v != net:
                bad.add(v)
            for m in (j * NX + i + di, (j + dj) * NX + i):
                v = self.fat[layer][m]
                if v and v != net:
                    bad.add(v)
        if fat:
            self._fat_clash(net, layer, i + di, j + dj, bad)
        return bad

    def via_clash(self, net, i, j):
        bad = set()
        n = j * NX + i
        for layer in (0, 1):
            v = self.occ[layer][n]
            if v and v != net:
                bad.add(v)
            self._fat_clash(net, layer, i, j, bad)
        return bad

    def _mark(self, net, path):
        nn, fat = self.nn, net in self.power
        for a, b in zip(path, path[1:]):
            la, na = divmod(a, nn)
            lb, nb = divmod(b, nn)
            if la != lb:
                if na not in self.joins.get(net, ()):
                    for layer in (0, 1):
                        self.occ[layer][na] = net
                        self.fat[layer][na] = net
                continue
            self.occ[la][na] = self.occ[la][nb] = net
            if fat:
                self.fat[la][na] = self.fat[la][nb] = net
            ia, ja, ib, jb = na % NX, na // NX, nb % NX, nb // NX
            if ia != ib and ja != jb:
                self.diag[la][(min(ia, ib), min(ja, jb), 0 if (ib - ia) == (jb - ja) else 1)] = net

    def unroute(self, net):
        self.paths.pop(net, None)
        self._clear()
        for other, paths in self.paths.items():
            for path in paths:
                self._mark(other, path)

    # ---- search
    def search(self, net, sources, targets, rip):
        """Cheapest way from any of the sources to any of the targets. A state
        here is (layer, node, direction of arrival), so that bends can be
        charged for: without that the tracks come out as staircases."""
        nn, fat = self.nn, net in self.power
        ti = [t % nn % NX for t in targets]
        tj = [t % nn // NX for t in targets]
        i0, i1, j0, j1 = min(ti), max(ti), min(tj), max(tj)
        joins = self.joins.get(net, ())
        steps = STEPS[:4] if fat else STEPS
        inboard = self.inboard

        def guess(i, j):
            dx = i0 - i if i < i0 else (i - i1 if i > i1 else 0)
            dy = j0 - j if j < j0 else (j - j1 if j > j1 else 0)
            return 10 * (dx + dy) if fat else 10 * max(dx, dy) + 4 * min(dx, dy)

        best, prev, heap = {}, {}, []
        for s in sources:
            best[s * 9 + 8] = 0
            n = s % nn
            heapq.heappush(heap, (guess(n % NX, n // NX), 0, s * 9 + 8))
        while heap:
            _, g, key = heapq.heappop(heap)
            if g > best[key]:
                continue
            s, came = divmod(key, 9)
            if s in targets:
                path = [s]
                while key in prev:
                    key = prev[key]
                    path.append(key // 9)
                return path[::-1]
            layer, n = divmod(s, nn)
            i, j = n % NX, n // NX
            for d, (di, dj, cost) in enumerate(steps):
                i2, j2 = i + di, j + dj
                if not (0 <= i2 < NX and 0 <= j2 < NY):
                    continue
                if came != 8:
                    turn = TURN[came][d]
                    if turn < 0:
                        continue
                    cost += turn
                n2 = j2 * NX + i2
                if not inboard[n2]:
                    continue
                own = self.seg_owner(layer, i, j, di, dj, fat)
                if own and own != net:
                    continue
                bad = self.step_clash(net, fat, layer, i, j, di, dj)
                if bad:
                    if not rip:
                        continue
                    cost += sum(RIP_COST * (1 + self.rips.get(v, 0)) for v in bad)
                # the top side likes to run across, the bottom side up and down
                if (dj if layer == 0 else di) and not (di and dj):
                    cost += 2
                g2 = g + cost
                key2 = (layer * nn + n2) * 9 + d
                if g2 < best.get(key2, 1e18):
                    best[key2] = g2
                    prev[key2] = key
                    heapq.heappush(heap, (g2 + guess(i2, j2), g2, key2))
            # to the other side: through a pad of this net, or through a new via
            if n in joins:
                cost = 1
            else:
                own = self.via_owner(n)
                if own and own != net:
                    continue
                bad = self.via_clash(net, i, j)
                cost = VIA_COST
                if bad:
                    if not rip:
                        continue
                    cost += sum(RIP_COST * (1 + self.rips.get(v, 0)) for v in bad)
            g2 = g + cost
            key2 = ((1 - layer) * nn + n) * 9 + 8
            if g2 < best.get(key2, 1e18):
                best[key2] = g2
                prev[key2] = key
                heapq.heappush(heap, (g2 + guess(i, j), g2, key2))
        return None

    def in_the_way(self, net, path):
        nn, fat, bad = self.nn, net in self.power, set()
        for a, b in zip(path, path[1:]):
            la, na = divmod(a, nn)
            lb, nb = divmod(b, nn)
            if la != lb:
                if na not in self.joins.get(net, ()):
                    bad |= self.via_clash(net, na % NX, na // NX)
            else:
                bad |= self.step_clash(net, fat, la, na % NX, na // NX, nb % NX - na % NX, nb // NX - na // NX)
        return bad

    def route_net(self, net):
        """Connect all terminals of one net. -> the nets taken out to make room, or None if it cannot be done."""
        terms = self.terms[net]
        joins = self.joins.get(net, ())
        nn = self.nn
        self.paths[net] = []
        tree = set(terms[0][2])
        done = {0}
        out = set()

        def grow(states):
            for s in states:
                tree.add(s)
                if s % nn in joins:
                    tree.add((s + nn) % (2 * nn))

        grow(terms[0][2])
        while len(done) < len(terms):
            for k, t in enumerate(terms):                # a terminal the tree already runs through
                if k not in done and tree.intersection(t[2]):
                    done.add(k)
                    grow(t[2])
            todo = [k for k in range(len(terms)) if k not in done]
            if not todo:
                break
            k = min(todo, key=lambda k: min(math.hypot(terms[k][0] - terms[d][0], terms[k][1] - terms[d][1])
                                            for d in done))
            path = self.search(net, terms[k][2], tree, False)
            if path is None:
                path = self.search(net, terms[k][2], tree, True)
                if path is None:
                    self.unroute(net)
                    return None
                for v in self.in_the_way(net, path):
                    self.rips[v] = self.rips.get(v, 0) + 1
                    self.unroute(v)
                    out.add(v)
            self.paths[net].append(path)
            self._mark(net, path)
            grow(path)
            done.add(k)
            grow(terms[k][2])
        return out

    def route(self, order, limit=600):
        queue, failed, count = list(order), [], 0
        while queue:
            net = queue.pop(0)
            count += 1
            if count > limit:
                failed.append(net)
                continue
            out = self.route_net(net)
            if out is None:
                failed.append(net)
                continue
            queue.extend(sorted(v for v in out if v not in queue))
        return failed

    # ---- result
    def tracks(self, net):
        """-> [(layer, [points])], [via points], split wherever another path of the net ends."""
        nn = self.nn
        ends = set()
        for path in self.paths.get(net, ()):
            ends.update((path[0], path[-1]))
        lines, vias = [], []
        for path in self.paths.get(net, ()):
            run = [path[0]]
            for a, b in zip(path, path[1:]):
                if a // nn != b // nn:
                    if len(run) > 1:
                        lines.append(run)
                    if a % nn not in self.joins.get(net, ()):
                        vias.append(a % nn)
                    run = [b]
                else:
                    run.append(b)
            if len(run) > 1:
                lines.append(run)
        out = []
        for run in lines:
            layer = run[0] // nn
            pts = [run[0]]
            for k in range(1, len(run)):
                if k + 1 < len(run) and run[k] not in ends:
                    a, b, c = run[k - 1] % nn, run[k] % nn, run[k + 1] % nn
                    if b - a == c - b:
                        continue
                pts.append(run[k])
                if run[k] in ends and k + 1 < len(run):
                    out.append((layer, [(lx(q % nn % NX), ly(q % nn // NX)) for q in pts]))
                    pts = [run[k]]
            if len(pts) > 1:
                out.append((layer, [(lx(q % nn % NX), ly(q % nn // NX)) for q in pts]))
        return out, [(lx(n % NX), ly(n // NX)) for n in sorted(set(vias))]


def pad_fixed(pad, net):
    """A pad as fixed copper."""
    x, y = mm(pad.GetPosition())
    mask = (1 if pad.IsOnLayer(F) else 0) | (2 if pad.IsOnLayer(B) else 0)
    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
        return Fixed(0, 3, seg=(x, y, x, y), r=ToMM(pad.GetDrillSize().x) / 2 + 0.06, pad=True)
    if not mask:
        return None
    layer = F if mask & 1 else B
    sx, sy = ToMM(pad.GetSize(layer).x), ToMM(pad.GetSize(layer).y)
    ang = math.radians(pad.GetOrientationDegrees())
    ca, sa = math.cos(ang), math.sin(ang)

    def tr(px, py):
        return x + px * ca + py * sa, y - px * sa + py * ca

    shape = pad.GetShape(layer)
    if shape == pcbnew.PAD_SHAPE_CIRCLE or (shape == pcbnew.PAD_SHAPE_OVAL and abs(sx - sy) < 1e-6):
        return Fixed(net, mask, seg=(x, y, x, y), r=sx / 2, pad=True)
    if shape == pcbnew.PAD_SHAPE_OVAL:
        h = abs(sx - sy) / 2
        a, b = (tr(-h, 0), tr(h, 0)) if sx > sy else (tr(0, -h), tr(0, h))
        return Fixed(net, mask, seg=a + b, r=min(sx, sy) / 2, pad=True)
    return Fixed(net, mask, poly=[tr(-sx / 2, -sy / 2), tr(sx / 2, -sy / 2), tr(sx / 2, sy / 2), tr(-sx / 2, sy / 2)],
                 pad=True)


def local_to_board(fp, px, py):
    x, y = mm(fp.GetPosition())
    ang = math.radians(fp.GetOrientationDegrees())
    ca, sa = math.cos(ang), math.sin(ang)
    return x + px * ca + py * sa, y - px * sa + py * ca


def slot_fanout():
    """The first stretch of each even slot pin that the card uses: down into
    the strip along the mating edge, out past pin 2 and up beside the
    connector, four to a side of the board. -> [(pin, layer 0/1, points)].
    The pin nearest the end takes the lane nearest the pads, so no two cross."""
    out = []
    for layer, pins in ((0, (2, 4, 6, 8)), (1, (10, 12, 18, 20))):
        for k, pin in enumerate(pins):
            x, y = slot_xy(pin)
            lane = Y_EVEN + LANE0 + LANE_PITCH * k
            xc = lx(I_SLOT - 2 - k)
            out.append((pin, layer, [(x, y), (x, lane), (xc, lane), (xc, ly(J_ODD - 2))]))
    return out


# U5 lies on its metal tab, which is its 3.3 V output: the copper under it
# belongs to +3V3. In the footprint's own coordinates (pins at y = 0):
TAB = (-2.7, -19.7, 7.8, -3.6)
TAB_NECK = (1.55, -3.6, 3.53, 0.0)      # from there to pin 2, between pins 1 and 3
TAB_HOLE = (2.54, -16.66)
TAB_HOLE_KEEP = 3.7                     # solder side, around the hole: room for a nut that is at 3.3 V
MODULE_KEEP = (-7.6, -9.4, 7.6, 8.2)    # under U4, component side: no tracks, no vias


def route_board(card, nets):
    """Fixed copper, terminals, and the search. -> the Router, the nets it could not finish."""
    r = Router(POWER_NETS)
    skip_term = set()           # pads that are no terminal of their own: (ref, pad number)
    extra_terms = {}            # net name -> [(x, y, [states])]
    drawn = []                  # tracks drawn by rule: (net name, layer 0/1, width, points)
    pin_net = {(ref, pin): name for name, nodes in nets.items() for ref, pin in nodes}
    nn = r.nn

    def state(layer, x, y):
        i, j = node_at(x, y)
        assert abs(lx(i) - x) < 1e-4 and abs(ly(j) - y) < 1e-4, (x, y)
        return layer * nn + j * NX + i

    # the slot's even pins
    for pin, layer, pts in slot_fanout():
        name = pin_net[("J1", str(pin))]
        drawn.append((name, layer, W_SLOT, pts))
        skip_term.add(("J1", str(pin)))
        extra_terms.setdefault(name, []).append((pts[-1][0], pts[-1][1], [state(layer, *pts[-1])]))
    for a, b, w in ((15, 16, W_PWR), (27, 26, W_SIG)):       # pin 16 to 15, pin 26 to 27
        name = pin_net[("J1", str(a))]
        assert pin_net[("J1", str(b))] == name
        for layer in (0, 1):
            drawn.append((name, layer, w, [slot_xy(b), slot_xy(a)]))
        skip_term.add(("J1", str(b)))

    # the module's pads: a short track straight out to the first lattice node clear of the pad
    u4 = card.fps["U4"]
    for pad, x, y, ux, uy in module_pads(u4):
        name = pin_net.get(("U4", pad.GetNumber()))
        skip_term.add(("U4", pad.GetNumber()))
        if name is None or len(nets[name]) < 2:
            continue
        i, j = node_at(x + 1.25 * ux, y + 1.25 * uy)
        if (lx(i) - x) * ux + (ly(j) - y) * uy < 1.25 - 1e-6:
            i, j = i + ux, j + uy
        end = (lx(i), ly(j))
        assert abs((end[0] - x) * uy) < 1e-4 and abs((end[1] - y) * ux) < 1e-4
        drawn.append((name, 0, W_PWR if name in POWER_NETS else W_SIG, [(x, y), end]))
        extra_terms.setdefault(name, []).append((end[0], end[1], [state(0, *end)]))
    box = MODULE_KEEP
    r.add(Fixed(0, 1, poly=[local_to_board(u4, *q) for q in
                            ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))]))
    # the regulator's tab
    u5 = card.fps["U5"]
    box = TAB
    r.add(Fixed(r.net("+3V3"), 1, poly=[local_to_board(u5, *q) for q in
                                        ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]))]))
    hx, hy = local_to_board(u5, *TAB_HOLE)
    r.add(Fixed(0, 2, seg=(hx, hy, hx, hy), r=TAB_HOLE_KEEP))

    # the antenna: from J4's pin to J5's centre pad, in a straight line. J4's metal body lies on the
    # component side over the first stretch, so that stretch runs on the solder side; one hole
    # brings it up between the two parts. Nothing else may run beside it or across it on either
    # side, so ground stays whole around it.
    j4, j5 = card.fps["J4"], card.fps["J5"]
    ant = pin_net[("J4", "1")]
    assert pin_net[("J5", "1")] == ant and len(nets[ant]) == 2, ant
    a, b = mm(j4.FindPadByNumber("1").GetPosition()), mm(j5.FindPadByNumber("1").GetPosition())
    cx, cy = mm(j5.GetPosition())
    d = 1 if b[1] > a[1] else -1            # the way from J4 to J5 along y
    assert abs(a[0] - b[0]) < 1e-4 and abs(b[1] - a[1]) > 6 and (cy - b[1]) * d > 1, (a, b, cy)
    i, j = node_at(a[0], b[1] - d * 1.65)
    v = (lx(i), ly(j))
    body = courtyard(j4)
    assert abs(v[0] - a[0]) < 1e-4 and 1.3 < abs(b[1] - v[1]) < 2.0, (a, v, b)
    assert (v[1] - body[3] if d > 0 else body[1] - v[1]) > RF_VIA[0] / 2 + 0.5, "the antenna's hole is under J4's body"
    drawn.append((ant, 1, W_RF, [a, v]))
    drawn.append((ant, 0, 1.0, [v, (b[0], b[1] - d * 0.2)]))    # as wide as J5's pad, and ending inside it
    r.rule_vias = [(ant, v[0], v[1]) + RF_VIA]
    r.add(Fixed(r.net(ant), 3, seg=(v[0], v[1], v[0], v[1]), r=RF_VIA[0] / 2))
    y1, y2 = sorted((a[1] - d * 1.3, b[1]))
    r.add(Fixed(0, 3, poly=[(a[0] - 1.3, y1), (a[0] + 1.3, y1), (a[0] + 1.3, y2), (a[0] - 1.3, y2)]))
    # no tracks under J4's barrel on either side, where a cut-out may yet be filed (ground is poured there)
    nx, n1, n2 = under_barrel()
    r.add(Fixed(0, 3, poly=[(nx, n1), (BOARD_W, n1), (BOARD_W, n2), (nx, n2)]))
    # no copper under J5 between its pads (the footprint says so too)
    y1, y2 = sorted((b[1], cy + d * 1.5))
    r.add(Fixed(0, 1, poly=[(cx - 1.3, y1), (cx + 1.3, y1), (cx + 1.3, y2), (cx - 1.3, y2)]))
    # J5's two shell pads: a short track outward to the lattice, for ground to arrive on
    for pad in j5.Pads():
        if pad.GetNumber() != "2":
            continue
        x, y = mm(pad.GetPosition())
        ux, uy = (x > cx + 0.1) - (x < cx - 0.1), (y > cy + 0.1) - (y < cy - 0.1)
        assert abs(ux) + abs(uy) == 1, (x, y, cx, cy)
        i, j = node_at(x + 1.25 * ux, y + 1.25 * uy)
        if (lx(i) - x) * ux + (ly(j) - y) * uy < 1.25 - 1e-6:
            i, j = i + ux, j + uy
        end = (lx(i), ly(j))
        assert abs((end[0] - x) * uy) < 1e-4 and abs((end[1] - y) * ux) < 1e-4, (x, y, end)
        drawn.append(("GND", 0, W_PWR, [(x, y), end]))
        extra_terms.setdefault("GND", []).append((end[0], end[1], [state(0, *end)]))

    # pads
    for ref, fp in sorted(card.fps.items()):
        for pad in fp.Pads():
            name = pad.GetNetname()
            f = pad_fixed(pad, r.net(name) if name else 0)
            if f is None:
                continue
            r.add(f)
            if not name or (ref, pad.GetNumber()) in skip_term or f.mask != 3:
                continue
            if ref == "U4" and pad.GetNumber() != "39":
                continue
            x, y = mm(pad.GetPosition())
            i, j = node_at(x, y)
            assert math.hypot(lx(i) - x, ly(j) - y) < 0.46, (ref, pad.GetNumber())
            n = j * NX + i
            r.terms.setdefault(r.net(name), []).append((x, y, [n, nn + n]))
            r.joins.setdefault(r.net(name), set()).add(n)
    for name, terms in extra_terms.items():
        r.terms.setdefault(r.net(name), []).extend(terms)
    for name, layer, width, pts in drawn:
        r.add_track(r.net(name), layer, width, pts)

    # shortest nets first, then the supplies, ground last
    def span(net):
        xs, ys = [t[0] for t in r.terms[net]], [t[1] for t in r.terms[net]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    todo = [net for net, terms in r.terms.items() if len(terms) > 1]
    signal = sorted((net for net in todo if net not in r.power), key=lambda net: (span(net), r.names[net]))
    supply = [r.ids[name] for name in POWER_NETS if r.ids.get(name) in todo]
    # a power net starts from where the power comes in
    for net in supply:
        r.terms[net].sort(key=lambda t: math.hypot(t[0] - slot_xy(15)[0], t[1] - slot_xy(15)[1]))
    failed = r.route(signal + supply)
    return r, drawn, [r.names[net] for net in failed]


def pours(card):
    """Ground on both sides, and the regulator's 3.3 V island under its tab."""
    w, h = BOARD_W, BOARD_H
    card.zone("GND", (F, B), [(0, 0), (w, 0), (w, h), (0, h)])
    u5 = card.fps["U5"]
    t, k = TAB, TAB_NECK
    shape = [(t[0], t[1]), (t[2], t[1]), (t[2], t[3]), (k[2], t[3]), (k[2], k[3] + 0.6), (k[0], k[3] + 0.6),
             (k[0], t[3]), (t[0], t[3])]
    card.zone("+3V3", (F,), [local_to_board(u5, *q) for q in shape], priority=1, solid=True)
    hx, hy = local_to_board(u5, *TAB_HOLE)
    ring = [(hx + TAB_HOLE_KEEP * math.cos(math.radians(a)), hy + TAB_HOLE_KEEP * math.sin(math.radians(a)))
            for a in range(0, 360, 15)]
    card.keepout((B,), ring, "U5 screw: a nut here is at 3.3 V")
    pcbnew.ZONE_FILLER(card.board).Fill(card.board.Zones())


# --------------------------------------------------------------- lettering
def ref_text(fp, x, y, angle=0, size=0.8):
    t = fp.Reference()
    t.SetPosition(pt(x, y))
    t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size)))
    t.SetTextThickness(FromMM(size * 0.15))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)


# Where a reference goes when the library's place for it is taken: x, y, angle
REF_AT = {
    "U1": (18.4, 54.9, 0), "U2": (8.9, 22.7, 90), "U3": (35.5, 25.3, 0), "U4": (56.0, 43.9, 0),
    "U5": (69.0, 3.9, 0), "C6": (39.3, 16.5, 0), "C7": (86.2, 9.7, 0),
    "J2": (45.1, 16.3, 90), "J3": (75.3, 58.6, 0), "RN1": (63.8, 44.5, 0),
    "JP1": (75.6, 62.6, 0), "D1": (79.4, 38.55, 0), "J1": (5.9, 60.3, 0),
    "J4": (81.6, 20.4, 0), "J5": (80.6, 17.6, 90),
}


def lettering(card):
    """Part numbers moved to where they can be read, and the board's own labels."""
    for ref, fp in card.fps.items():
        pads = [mm(p.GetPosition()) for p in fp.Pads()]
        if ref in REF_AT:
            x, y, angle = REF_AT[ref]
            ref_text(fp, x, y, angle, 0.8 if ref in ("JP1", "D1", "C6", "C7", "RN1", "J4", "J5") else 1.0)
        elif len(pads) == 2 and ref[0] in "RC":          # between its two pads, along the part
            (ax, ay), (bx, by) = pads
            ref_text(fp, (ax + bx) / 2, (ay + by) / 2, 90 if abs(ax - bx) < 0.1 else 0)
    text = card.text
    text("COMPAQ WIFI MODEM", 20.0, 4.6, size=1.6)
    text("Portable 486c Enhanced Options Slot", 20.0, 7.3, size=0.8)
    text("rev %s  %s" % (REV, DATE), 20.0, 9.4, size=0.9)
    text(AUTHOR, 20.0, 11.4, size=0.8)
    # the slot: pin numbers at both ends, above the receptacle's body
    ytop = Y_EVEN + EDGE_TO_EVEN - BODY_DEPTH - 1.0
    text("1", SLOT_X1, ytop, size=0.8)
    text("49", SLOT_X1 + 24 * P, ytop, size=0.8)
    for n in (1, 2, 49, 50):
        x, y = slot_xy(n)
        text(str(n), x + (-1.5 if n < 3 else 1.7), y + (0.15 if n % 2 == 0 else -0.15), layer=pcbnew.B_SilkS, size=0.8)
    # J2, the display: names under the pins, and the room the plug takes
    j2 = card.fps["J2"]
    for pad, name in zip(sorted(j2.Pads(), key=lambda q: int(q.GetNumber())), ("GND", "3V3", "SCL", "SDA")):
        x, y = mm(pad.GetPosition())
        text(name, x, y + 1.3, size=0.8, angle=90, just="R")
    x1, x4 = mm(j2.FindPadByNumber("1").GetPosition()), mm(j2.FindPadByNumber("4").GetPosition())
    text("DISPLAY", (x1[0] + x4[0]) / 2, x1[1] - 14.2, size=1.0)
    plug = (x1[0] - 1.4, x1[1] - 18.2, x4[0] + 1.4, x1[1] - 4.0)
    for a, b in (((plug[0], plug[1]), (plug[2], plug[1])), ((plug[2], plug[1]), (plug[2], plug[3])),
                 ((plug[2], plug[3]), (plug[0], plug[3])), ((plug[0], plug[3]), (plug[0], plug[1]))):
        card.line(pcbnew.F_Fab, a, b, 0.1)
    text("plug of the display cable", (plug[0] + plug[2]) / 2, plug[1] + 1.2, layer=pcbnew.F_Fab, size=0.6)
    # J3, programming
    j3 = card.fps["J3"]
    names = {"1": "EN", "2": "VDD", "3": "TXD", "4": "GND", "5": "RXD", "6": "IO0"}
    for pad in j3.Pads():
        x, y = mm(pad.GetPosition())
        left = int(pad.GetNumber()) % 2 == 1
        text(names[pad.GetNumber()], x + (-1.6 if left else 1.6), y, size=0.8, just="R" if left else "L")
    for ref, name in (("SW1", "RESET"), ("SW2", "BOOT")):
        pads = [mm(q.GetPosition()) for q in card.fps[ref].Pads()]
        xm, ym = sum(q[0] for q in pads) / 4, sum(q[1] for q in pads) / 4
        ref_text(card.fps[ref], xm, ym)
        text(name, xm, max(q[1] for q in pads) + 2.0, size=0.9)
    x, y = mm(card.fps["JP1"].FindPadByNumber("2").GetPosition())
    text("5V IN", x + 2.5, y - P, size=0.8, angle=90)
    # the lamp: which lead is which, as far as every maker agrees
    x, y = mm(card.fps["D1"].FindPadByNumber("2").GetPosition())
    text("K", x - 1.7, y, size=0.8)
    x, y = mm(card.fps["J4"].FindPadByNumber("1").GetPosition())
    text("ANT", x + 8.3, y - 7.35, size=0.8)
    # solder side
    text("COMPAQ WIFI MODEM rev %s" % REV, 20.0, 4.6, layer=pcbnew.B_SilkS, size=1.2)
    text(AUTHOR, 20.0, 6.8, layer=pcbnew.B_SilkS, size=0.8)


def check_marks(card):
    """For the full-size print: the measured dimensions written out, and a line
    to check the print's scale with. All on Cmts.User, so none of it is made."""
    c = pcbnew.Cmts_User
    w, h = BOARD_W, BOARD_H
    note = lambda s, x, y, size=1.2: card.text(s, x, y, layer=c, size=size, just="L")
    card.dim((0, 0), (w, 0), -5)
    card.dim((0, h), (0, 0), -5)
    card.dim((0, h), (SLOT_X1, h), 5)
    y = -12
    note("Compaq WiFi modem card, rev %s, %s: seen from the component side, full size" % (REV, DATE), 0, y - 5, 1.5)
    note("The mating edge is at the bottom. The right-hand end points to the rear of the machine.", 0, y - 2)
    y = h + 14
    card.line(c, (0, y), (50, y), 0.15)
    for k in range(6):
        card.line(c, (10 * k, y - 1.5), (10 * k, y + 1.5), 0.15)
    note("50 mm: print at 100 % (actual size) and check this line with a ruler", 53, y)
    ends = {True: "left-hand", False: "right-hand"}
    rows = ["MEASURED FROM PHOTOS OF THE COMPAQ MODEM, TO ABOUT 0.5 mm. A PRINT OF THE OUTLINE, SLOT PINS AND "
            "MOUNTING POINTS WAS CHECKED AGAINST THE MODEM (2026-12-22)",
            "board  %g x %g" % (w, h),
            "slot pins 1 and 2  %g from the left-hand end to the pins' centres, pitch %g" % (SLOT_X1, P),
            "even row of slot pins  %g from the mating edge" % EDGE_TO_EVEN]
    for ref, (x, yy) in sorted(HOLES.items()):
        left, top = x < w / 2, yy < h / 2
        rows.append("mounting point %s  %g from the %s end, %g from the %s edge, hole %g"
                    % (ref, round(x if left else w - x, 3), ends[left],
                       round(yy if top else h - yy, 3), "far" if top else "mating", HOLE_DRILL))
    # the rear end: where the modem's two telephone jacks were, and what is there now
    j4 = card.fps["J4"]
    ja = mm(j4.FindPadByNumber("1").GetPosition())[1]
    lamp = [mm(q.GetPosition())[1] for q in card.fps["D1"].Pads()]
    jb = (min(lamp) + max(lamp)) / 2
    barrel = mm(j4.FindPadByNumber("1").GetPosition())[0] + JACK_END
    tip = mm(card.fps["D1"].FindPadByNumber("1").GetPosition())[0] + LAMP_REACH
    x2, x3, mid = w + JACKS_OVER, w + JACKS_OVER + CASE_BACK, sum(JACKS_Y) / 2
    # the front of the two telephone jacks: a line where their faces are, its two ends and the middle wall
    card.line(c, (x2, JACKS_Y[0]), (x2, JACKS_Y[1]), 0.2)
    for yy in JACKS_Y + (mid,):
        card.line(c, (x2 - 3, yy), (x2 + 1.5, yy), 0.2)
    card.line(c, (x3, JACKS_Y[0] - 5), (x3, JACKS_Y[1] + 5), 0.2)
    note("far side of the telephone jacks' front  %g" % JACKS_Y[0], x3 + 2, JACKS_Y[0], 1.0)
    note("wall between the two jacks  %g" % mid, x3 + 2, mid, 1.0)
    note("mating side of the jacks' front  %g" % JACKS_Y[1], x3 + 2, JACKS_Y[1], 1.0)
    note("outside of the machine's back (door)", x3 - 3, JACKS_Y[1] + 6.5, 1.0)
    note("telephone jacks' faces", x3 + 2, JACKS_Y[0] - 4.2, 1.0)
    card.line(c, (x2, JACKS_Y[0] - 4.2), (x3 + 1, JACKS_Y[0] - 4.2), 0.1)
    card.line(c, (x2, JACKS_Y[0] - 4.2), (x2, JACKS_Y[0]), 0.1)
    for name, yy in (("antenna J4  %g" % round(ja, 2), ja), ("lamp D1  %g" % round(jb, 2), jb)):
        card.line(c, (w - 14, yy), (x3 + 1, yy), 0.1)
        note(name, x3 + 2, yy, 1.0)
    rows.append("THE FRONT OF THE MODEM'S TWO TELEPHONE JACKS, at the right-hand end: %g wide by calipers; its end nearer "
                "the mating edge checked against the modem on a print (2026-12-23)" % JACKS_WIDE)
    rows.append("    its two ends %g and %g from the far edge, the middle of the wall between the jacks at %g" % (JACKS_Y + (mid,)))
    rows.append("    FROM PHOTOS, NOT YET CHECKED: its face is 0 to 1.3 past the board's end, drawn at %g" % JACKS_OVER)
    rows.append("    the outside of the machine's back, where the sliding door is: about %g beyond that face (the user's figure)"
                % CASE_BACK)
    rows.append("antenna jack J4  centre line %g from the far edge (%g from the mating edge); "
                "its barrel ends %g past the board's end" % (round(ja, 2), round(h - ja, 2), round(barrel - w, 2)))
    rows.append("    by the jack's drawing (Amphenol RF 132136RP): the barrel's centre line is %g over the board's top side, "
                "the top of its body %g, and its legs reach %g under the body" % (JACK_AXIS, JACK_TALL, JACK_LEGS))
    nx, n1, n2 = under_barrel()
    rows.append("    no cut-out under J4's barrel: an antenna up to %g across clears the board. No tracks or parts for %g x %g "
                "there, so that one can be filed" % (round(2 * JACK_AXIS, 1), round(w - nx, 3), round(n2 - n1, 2)))
    rows.append("lamp D1  centre line %g from the far edge (%g from the mating edge); "
                "its tip is %g past the board's end" % (round(jb, 2), round(h - jb, 2), round(tip - w, 2)))
    rows.append("the opening in the machine's back: %g wide, %g high (the user's figures, 2026-12-23); "
                "the user's antenna fills one jack's half of it, %g wide" % (OPENING + (UNDER_BARREL,)))
    for k, row in enumerate(rows):
        note(row, 0, y + 6 + 2.6 * k)
    for ref, (x, yy) in HOLES.items():
        card.text(ref, x + (4.2 if x < w / 2 else -4.2), yy, layer=c, size=1.0)


def build(route=True):
    ensure_library()
    parts, nets = read_netlist()
    missing = sorted(r for r, part in parts.items() if not part[1])
    if missing:
        sys.exit("no footprint in the schematic for %s: run gen_schematic.py first" % ", ".join(missing))
    card = Card()
    card.outline()

    # ---- parts
    x1, y1 = slot_xy(1)
    for ref, (value, fpn, path, descr) in sorted(parts.items()):
        fpname = fpn.split(":")[-1]
        if ref == "J1":
            fp = card.place(ref, fpname, value, x1, y1, 0, path)
        else:
            fp = card.place(ref, fpname, value, *placed(ref), path)
        fp.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(descr)
    for ref, (x, y) in sorted(HOLES.items()):
        fp = card.place(ref, HOLE_FP, "shield" if ref != "H3" else "mount", x, y, 0)
        fp.Reference().SetVisible(False)
    unknown = sorted(set(PLACE) - set(parts))
    assert not unknown, unknown
    align_module(card.fps["U4"])
    report_overlaps(card)

    # ---- nets on pads
    pin_net = {}
    for name, nodes in nets.items():
        for ref, pin in nodes:
            pin_net[(ref, pin)] = name
    for ref, fp in card.fps.items():
        for pad in fp.Pads():
            num = pad.GetNumber()
            if ref in HOLES:
                pad.SetNet(card.net("GND"))
            elif (ref, num) in pin_net:
                pad.SetNet(card.net(pin_net[(ref, num)]))
            else:
                assert num == "", (ref, num)

    # ---- tracks
    failed = []
    if route:
        router, drawn, failed = route_board(card, nets)
        for name, layer, width, pts in drawn:
            card.track(name, LAYER[layer], width, pts)
        for name, x, y, d, drill in router.rule_vias:
            card.via(name, x, y, d, drill)
        nvia = length = 0
        for net in sorted(router.paths):
            name = router.names[net]
            lines, vias = router.tracks(net)
            for layer, pts in lines:
                card.track(name, LAYER[layer], W_PWR if net in router.power else W_SIG, pts)
                length += sum(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(pts, pts[1:]))
            for x, y in vias:
                card.via(name, x, y)
            nvia += len(vias)
        print("routed %d nets: %.0f mm of track, %d vias, %d nets taken out and redone on the way"
              % (len(router.paths), length, nvia, sum(router.rips.values())))
        if failed:
            print("NOT ROUTED:", ", ".join(failed))
        pours(card)
    lettering(card)
    check_marks(card)
    return card, parts, nets, failed


def write_project():
    """The project file: KiCad keeps a board's design rules there, not in the board."""
    netclass = dict(clearance=CLEAR, via_diameter=VIA_D, via_drill=VIA_DRILL)
    pro = {
        "board": {"design_settings": {"rules": {
            "min_clearance": 0.15,
            "min_copper_edge_clearance": EDGE_CLEAR,
            "min_hole_clearance": 0.2,
            "min_hole_to_hole": 0.25,
            "min_through_hole_diameter": 0.3,
            "min_track_width": 0.15,
            "min_via_annular_width": 0.13,
            "min_via_diameter": 0.5,
            "min_silk_clearance": 0.0,
            "min_text_height": 0.8,
            "min_text_thickness": 0.1,
        }, "rule_severities": {
            # A ground pad that the pour reaches with fewer than two spokes. Every
            # ground pad is also joined by a track, and the check for unconnected
            # pads is on, so this says nothing about the circuit.
            "starved_thermal": "ignore",
        }}},
        "meta": {"filename": NAME + ".kicad_pro", "version": 3},
        "net_settings": {
            "classes": [dict(netclass, name="Default", track_width=W_SIG),
                        dict(netclass, name="Power", track_width=W_PWR)],
            "netclass_patterns": [{"netclass": "Power", "pattern": name} for name in POWER_NETS],
            "meta": {"version": 4},
        },
    }
    with open(os.path.join(HERE, NAME + ".kicad_pro"), "w") as f:
        json.dump(pro, f, indent=2)
        f.write("\n")


def drc():
    """KiCad's own check of the board, and of the board against the schematic."""
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "drc.json")
        r = run("kicad-cli", "pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json",
                "-o", report, OUT)
        if not os.path.exists(report):
            print(r.stdout)
            return False
        d = json.load(open(report))
    found = [(key, v) for key in ("violations", "unconnected_items", "schematic_parity") for v in d.get(key, [])]
    if not found:
        print("DRC: clean, and the board matches the schematic")
        return True
    count = {}
    for key, v in found:
        k = (v["severity"], v["type"])
        count[k] = count.get(k, 0) + 1
    print("DRC: %d findings" % len(found))
    for (sev, kind), n in sorted(count.items()):
        print("  %3d %-7s %s" % (n, sev, kind))
    shown = {}
    for key, v in found:
        shown[v["type"]] = shown.get(v["type"], 0) + 1
        if shown[v["type"]] > (40 if "--all" in sys.argv else 4):
            continue
        print("  -", v["description"])
        for item in v.get("items", []):
            print("      %s at %.2f, %.2f" % (item["description"], item["pos"]["x"] - OX, item["pos"]["y"] - OY))
    return not any(v["severity"] == "error" for _, v in found)


FAB_LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"


def exports(fab):
    """Pictures of both sides and the full-size print; with fab, the files a board maker asks for."""
    made = []

    def export(name, *cmd):
        path = os.path.join(HERE, name)
        r = run("kicad-cli", "pcb", *cmd, "-o", path, OUT)
        if r.returncode or not os.path.exists(path):
            print("could not export %s:\n%s" % (name, r.stdout + r.stderr))
            return False
        made.append(name)
        return True

    ok = True
    for side in ("top", "bottom"):
        ok &= export("%s-%s.png" % (NAME, side), "render", "--side", side, "-w", "1760", "-h", "1300",
                     "--zoom", "1.35", "--background", "opaque")
    ok &= export(NAME + "-1to1.pdf", "export", "pdf", "--mode-single", "--scale", "1", "--black-and-white",
                 "--sketch-pads-on-fab-layers", "-l", "Edge.Cuts,F.Fab,Cmts.User")
    if fab:
        os.makedirs(os.path.join(HERE, "fab"), exist_ok=True)
        ok &= export("fab/", "export", "gerbers", "-l", FAB_LAYERS, "--subtract-soldermask")
        ok &= export("fab/", "export", "drill", "--format", "excellon", "--excellon-units", "mm")
        made = [m for m in made if m != "fab/"]
        files = sorted(f for f in os.listdir(os.path.join(HERE, "fab")) if not f.endswith(".gbrjob"))
        with zipfile.ZipFile(os.path.join(HERE, NAME + "-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                z.write(os.path.join(HERE, "fab", f), f)
        made.append("%s-gerbers.zip (%d files, also in fab/)" % (NAME, len(files)))
        print("Before ordering: check the dimensions under MEASURED with calipers on the modem.")
    print("exported", ", ".join(made))
    return ok


def main():
    route = "--no-route" not in sys.argv
    fab = "--fab" in sys.argv
    if fab and not route:
        sys.exit("--fab needs the routed board: leave out --no-route")
    card, parts, nets, failed = build(route)
    pcbnew.SaveBoard(OUT, card.board)
    write_project()
    print("wrote", os.path.relpath(OUT))
    if not route:
        return 0
    ok = drc() and not failed
    if fab and not ok:
        print("no files for the board maker: the board has errors")
    return 0 if exports(fab and ok) and ok else 1


if __name__ == "__main__":
    sys.exit(main())
