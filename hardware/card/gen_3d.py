#!/usr/bin/python3
"""Pictures of the card with its parts on it, from KiCad's 3D viewer.

    /usr/bin/python3 gen_3d.py [--open] [--fetch] [--models DIR] [--only NAME]

Run it after gen_board.py. It reads wifimodem-card.kicad_pcb, changes
nothing in it, and writes

    wifimodem-card-3d.png           seen from the mating edge
    wifimodem-card-3d-rear.png      seen from the rear end: antenna jack and lamp
    wifimodem-card-3d-top.png       straight from above

With --open it writes no pictures. It puts a copy of the board with every
model on it into 3dview/ (which git ignores) and starts KiCad's board
editor on that copy: View > 3D Viewer, or Alt+3, then shows the card to
turn about. The copy is for looking at, not for making the board from.

Most parts are KiCad's own models (STEP files), which the footprints name,
and the module is Espressif's. They are in 3dmodels/ beside this file (see
the README there for where each is from). They are looked for in the
folder --models gives, the folder KICAD10_3DMODEL_DIR names,
/usr/share/kicad/3dmodels and 3dmodels/. --fetch gets any that are missing
from KiCad's library on GitLab and Espressif's on GitHub into 3dmodels/.

This is a mock-up, good for seeing where the parts are and how high they
stand, not for checking fits:

- Two parts are their makers' own models if those are in 3dmodels/makers/:
  the antenna jack J4 (Amphenol RF's 132136RP.stp) and the UART's PLCC
  socket (Amphenol FCI's 54020-44030LF.stp). Amphenol's sites give them to
  people, not to scripts, so --fetch cannot get them: download them from
  the parts' pages. Without them the two are drawn here as plain shapes,
  the jack from Amphenol's drawing and the socket as a box of its size.
- KiCad has no model for three more things, and they are drawn here from
  their dimensions: the UART in its socket (how deep it sits is read from
  the socket's model, not measured), the slot receptacle J1 (height from a
  photo) and the lamp D1 lying down.
- The two DIP sockets get KiCad's chips set into them.
- The U.FL cable, the display cable, the antenna and the shield are not
  drawn.
"""
import gzip
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

import pcbnew

from gen_board import JACK_AXIS, JACK_END, JACK_LEGS, JACK_TALL, LAMP_BACK, LAMP_BASE, LAMP_LENGTH, P, \
    BODY_DEPTH, BODY_OVER, EDGE_TO_EVEN

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "wifimodem-card.kicad_pcb")
LOCAL = os.path.join(HERE, "3dmodels")
VIEW = os.path.join(HERE, "3dview")     # --open: the board's copy with its models, and the shapes drawn here
VAR = "KICAD10_3DMODEL_DIR"
SOURCE = "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/10.0.0/"      # KiCad's library
# The module is Espressif's own model, from its KiCad library. It is in mm with its corner at the
# origin (Espressif's footprint, which has KiCad's pad positions, moves it by MODULE_AT), and VRML
# counts in tenths of an inch here, hence the scale
MODULE = "espressif.3dshapes/ESP32-WROOM-32UE.wrl"
MODULE_AT, MODULE_SCALE = (-9.0, -9.6, 0.0), 1 / 2.54
ELSEWHERE = {MODULE: "https://raw.githubusercontent.com/espressif/kicad-libraries/main/3dmodels/" + MODULE}
# Models the footprints name that are not used: KiCad's library has none of the three
UNUSED = ("RF_Module.3dshapes/ESP32-WROOM-32UE.step", "Package_LCC.3dshapes/PLCC-44_THT-Socket.step",
          "Connector_Coaxial.3dshapes/SMA_Amphenol_901-143_Horizontal.step")
# KiCad's chips, set into the two DIP sockets
CHIPS = {"U2": "Package_DIP.3dshapes/DIP-14_W7.62mm.step", "U3": "Package_DIP.3dshapes/DIP-20_W7.62mm.step"}
CHIP_UP = 3.5           # how far a chip in a socket stands over the board
# The antenna jack's model from its maker, Amphenol RF's 132136RP.stp, if it is here. It is one solid
# with no colour. Its origin is the pin, its barrel runs toward -x and its legs toward +z, and the top
# of its body is at z = 0: it is turned over and round, and lifted by the body's height
JACK_MODEL = os.path.join(LOCAL, "makers", "132136RP.stp")
JACK_TURN = (180, 0, 90)
# The PLCC socket's model from its maker, Amphenol FCI's 54020-44030LF.stp, if it is here. Its origin is a
# corner of the body's top, and its marked corner is where the footprint's is. The body's width and its
# height over the board are its drawing's (54020 rev K). Read from the model: the standoffs in its well
# that the chip's body lies on
SOCKET_MODEL = os.path.join(LOCAL, "makers", "54020-44030LF.stp")
SOCKET_WIDE, SOCKET_HIGH, CHIP_SEAT = 23.18, 8.15, 3.25
SOCKET_BROWN = (0.30, 0.19, 0.12)       # its data sheet: the housing is brown; the model comes grey
CHIP_WIDE, CHIP_THICK = 16.6, 3.8       # the UART's PLCC-44 body
RECEPT_HIGH = 3.9       # the slot receptacle: two rows of contacts 1.27 mm apart, from a side-view photo
LAMP_AXIS = 3.0         # the lamp's centre line over the board: its 5.8 mm flange lies on the board

VIEWS = (
    # name, size, what kicad-cli is told
    ("wifimodem-card-3d.png", (2000, 1400), ("--perspective", "--rotate", "-52,0,22", "--zoom", "0.92")),
    ("wifimodem-card-3d-rear.png", (2000, 1400), ("--perspective", "--rotate", "-62,0,-118", "--zoom", "0.92")),
    ("wifimodem-card-3d-top.png", (2000, 1500), ("--side", "top", "--zoom", "0.95")),
)


# ------------------------------------------------------------- shapes
class Mesh:
    """Triangles and four-cornered faces of one colour, in mm: x and y as in the footprint (y down the
    page), z up from the board's top side."""

    def __init__(self, colour, shine=0.3, clear=0.0):
        self.colour, self.shine, self.clear = colour, shine, clear
        self.pts, self.faces = [], []

    def face(self, inside, *corners):
        """A flat face. inside: a point of the solid it bounds, which says which way it faces."""
        n = len(self.pts)
        self.pts.extend(corners)
        self.faces.append((tuple(range(n, n + len(corners))), inside))

    def box(self, x1, y1, z1, x2, y2, z2):
        (x1, x2), (y1, y2), (z1, z2) = sorted((x1, x2)), sorted((y1, y2)), sorted((z1, z2))
        c = [(x, y, z) for z in (z1, z2) for y in (y1, y2) for x in (x1, x2)]
        mid = ((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2)
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.face(mid, *(c[k] for k in q))
        return self

    def rod(self, a, b, r, n=36):
        """A round rod from a to b, which differ in one coordinate only, with flat ends."""
        k = max(range(3), key=lambda q: abs(a[q] - b[q]))
        u, v = [q for q in range(3) if q != k]

        def ring(end):
            out = []
            for s in range(n):
                p = list(end)
                p[u] += r * math.cos(2 * math.pi * s / n)
                p[v] += r * math.sin(2 * math.pi * s / n)
                out.append(tuple(p))
            return out
        ra, rb = ring(a), ring(b)
        mid = tuple((p + q) / 2 for p, q in zip(a, b))
        for s in range(n):
            t = (s + 1) % n
            self.face(mid, ra[s], ra[t], rb[t], rb[s])
        self.face(mid, *ra)
        self.face(mid, *rb)
        return self

    def dome(self, centre, r, n=36, m=9):
        """Half a ball on the end of a rod along x, bulging toward +x."""
        cx, cy, cz = centre

        def pt(i, s):
            lat, lon = (math.pi / 2) * i / m, 2 * math.pi * s / n
            return cx + r * math.sin(lat), cy + r * math.cos(lat) * math.cos(lon), cz + r * math.cos(lat) * math.sin(lon)
        for i in range(m):
            for s in range(n):
                if i + 1 < m:
                    self.face(centre, pt(i, s), pt(i, s + 1), pt(i + 1, s + 1), pt(i + 1, s))
                else:
                    self.face(centre, pt(i, s), pt(i, s + 1), pt(m, 0))
        return self


def outward(pts, face, inside):
    """The face's corners in the order that makes it face away from `inside` (Newell's normal)."""
    n = [0.0, 0.0, 0.0]
    for a, b in zip(face, face[1:] + face[:1]):
        (x1, y1, z1), (x2, y2, z2) = pts[a], pts[b]
        n[0] += (y1 - y2) * (z1 + z2)
        n[1] += (z1 - z2) * (x1 + x2)
        n[2] += (x1 - x2) * (y1 + y2)
    c = [sum(pts[k][q] for k in face) / len(face) - inside[q] for q in range(3)]
    return face if sum(p * q for p, q in zip(n, c)) >= 0 else tuple(reversed(face))


def write_wrl(path, meshes):
    """KiCad reads VRML in units of a tenth of an inch, with y up the page."""
    out = ["#VRML V2.0 utf8"]
    for m in meshes:
        pts = [(x / 2.54, -y / 2.54, z / 2.54) for x, y, z in m.pts]
        faces = [outward(pts, f, (i[0] / 2.54, -i[1] / 2.54, i[2] / 2.54)) for f, i in m.faces]
        r, g, b = m.colour
        out.append("Shape { appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f "
                   "specularColor %.3f %.3f %.3f ambientIntensity 0.3 shininess %.2f transparency %.2f } }"
                   % (r, g, b, m.shine, m.shine, m.shine, m.shine, m.clear))
        out.append("geometry IndexedFaceSet { solid FALSE creaseAngle 0.6 coord Coordinate { point [")
        out.append(",\n".join("%.4f %.4f %.4f" % q for q in pts))
        out.append("] } coordIndex [")
        out.append(",\n".join(", ".join(str(k) for k in f) + ", -1" for f in faces))
        out.append("] } }")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


GOLD, TIN, BLACK = (0.83, 0.68, 0.32), (0.75, 0.75, 0.77), (0.07, 0.07, 0.08)


def jack():
    """J4, origin at its pin, the barrel toward -y."""
    gold = Mesh(GOLD, 0.6)
    gold.box(-3.5, -3.5, 0, 3.5, 3.5, JACK_TALL)
    z = JACK_AXIS
    gold.rod((0, -3.5, z), (0, -5.0, z), 2.7)                  # the neck in front of the body
    gold.rod((0, -5.0, z), (0, -JACK_END, z), 3.175)           # 1/4 in thread
    y = -6.9
    while y > -JACK_END + 0.3:                                 # a few turns of it
        gold.rod((0, y, z), (0, y - 0.3, z), 3.32)
        y -= 0.7
    for x in (-2.54, 2.54):
        for yy in (-2.54, 2.54):
            gold.box(x - 0.51, yy - 0.51, 0, x + 0.51, yy + 0.51, -JACK_LEGS)
    gold.rod((0, 0, 0), (0, 0, -JACK_LEGS), 0.635)
    white = Mesh((0.93, 0.93, 0.9), 0.1)
    white.rod((0, -JACK_END, z), (0, -JACK_END - 0.02, z), 2.3)    # the insulator in the barrel's mouth
    pin = Mesh(GOLD, 0.6)
    pin.rod((0, -JACK_END, z), (0, -JACK_END - 0.25, z), 0.47)     # RP-SMA: a pin in the jack
    return [gold, white, pin]


def lamp():
    """D1, origin at its first lead, lying along +x."""
    y, z, x1 = 1.5 * P, LAMP_AXIS, LAMP_BASE
    body = Mesh((0.93, 0.93, 0.96), 0.5, 0.25)
    body.rod((x1, y, z), (x1 + 1.0, y, z), 2.9)
    r = 2.5
    x2 = x1 + LAMP_LENGTH - r
    body.rod((x1 + 1.0, y, z), (x2, y, z), r)
    body.dome((x2, y, z), r)
    wire = Mesh(TIN, 0.5)
    for k in range(4):
        yy, x = k * P, (0 if k % 2 == 0 else -LAMP_BACK)
        wire.box(x - 0.25, yy - 0.25, z - 0.25, x1, yy + 0.25, z + 0.25)
        wire.box(x - 0.25, yy - 0.25, -2.5, x + 0.25, yy + 0.25, z + 0.25)
    return [body, wire]


def chip(mid):
    """U1 itself, lying in its socket. mid: the middle of the footprint."""
    (cx, cy), c, top = mid, CHIP_WIDE / 2, CHIP_SEAT + CHIP_THICK
    body = Mesh((0.2, 0.2, 0.21), 0.25)
    body.box(cx - c, cy - c, CHIP_SEAT, cx + c, cy + c, top)
    dot = Mesh((0.6, 0.6, 0.6), 0.1)
    dot.rod((cx, cy - c + 1.5, top), (cx, cy - c + 1.5, top + 0.03), 0.6)      # pin 1 is in the middle of this side
    return [body, dot]


def socket(mid):
    """U1's PLCC socket as a plain frame with contacts, for when its maker's model is not here."""
    (cx, cy), h, wall, c, floor = mid, SOCKET_HIGH, 2.2, CHIP_WIDE / 2, CHIP_SEAT - 0.5
    x1, y1, x2, y2 = cx - SOCKET_WIDE / 2, cy - SOCKET_WIDE / 2, cx + SOCKET_WIDE / 2, cy + SOCKET_WIDE / 2
    frame = Mesh((0.16, 0.13, 0.11), 0.15)
    frame.box(x1, y1, 0, x2, y2, floor)
    frame.box(x1, y1, floor, x2, y1 + wall, h)
    frame.box(x1, y2 - wall, floor, x2, y2, h)
    frame.box(x1, y1 + wall, floor, x1 + wall, y2 - wall, h)
    frame.box(x2 - wall, y1 + wall, floor, x2, y2 - wall, h)
    contacts = Mesh(TIN, 0.5)
    for k in range(11):
        t = (k - 5) * 1.27
        contacts.box(cx + t - 0.3, cy - c - 1.0, floor, cx + t + 0.3, cy - c, h - 0.3)
        contacts.box(cx + t - 0.3, cy + c, floor, cx + t + 0.3, cy + c + 1.0, h - 0.3)
        contacts.box(cx - c - 1.0, cy + t - 0.3, floor, cx - c, cy + t + 0.3, h - 0.3)
        contacts.box(cx + c, cy + t - 0.3, floor, cx + c + 1.0, cy + t + 0.3, h - 0.3)
    return [frame, contacts]


def receptacle():
    """J1, origin at pin 1, opening toward the mating edge (+y)."""
    edge = P + EDGE_TO_EVEN
    body = Mesh(BLACK, 0.15)
    body.box(-BODY_OVER, edge - BODY_DEPTH, 0, 24 * P + BODY_OVER, edge, RECEPT_HIGH)
    holes = Mesh((0.45, 0.38, 0.2), 0.3)
    for k in range(25):
        for z in (1.3, 1.3 + P):
            holes.box(k * P - 0.32, edge, z - 0.32, k * P + 0.32, edge + 0.03, z + 0.32)
    tails = Mesh(TIN, 0.5)
    for k in range(25):
        for yy in (0, P):
            tails.box(k * P - 0.2, yy - 0.2, 0, k * P + 0.2, yy + 0.2, -2.2)
    return [body, holes, tails]


# ------------------------------------------------------------- models
def needed(board):
    """The models this board wants, as paths under a library folder."""
    out = set(CHIPS.values()) | {MODULE}
    for fp in board.GetFootprints():
        for m in fp.Models():
            if m.m_Filename.startswith("${%s}/" % VAR):
                out.add(m.m_Filename.split("/", 1)[1])
    return sorted(out - set(UNUSED))


def fetch(name):
    path = os.path.join(LOCAL, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print("fetching", name)
    with urllib.request.urlopen(ELSEWHERE.get(name, SOURCE + name), timeout=180) as r:
        data = r.read()
    if data[:2] == b"\x1f\x8b":         # Espressif's VRML comes packed
        data = gzip.decompress(data)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)


def locate(names, given, fetching):
    """Where each model is: {name: path}. Fetches the missing ones first if asked to."""
    places = [q for q in (given, os.environ.get(VAR), "/usr/share/kicad/3dmodels", LOCAL) if q]
    found = {}
    for name in names:
        hits = [os.path.join(q, name) for q in places if os.path.exists(os.path.join(q, name))]
        if not hits and fetching:
            fetch(name)
            hits = [os.path.join(LOCAL, name)]
        if hits:
            found[name] = hits[0]
    missing = [name for name in names if name not in found]
    if missing:
        sys.exit("These part models are not in %s:\n  %s\nRun this with --fetch to get them from KiCad's "
                 "library on GitLab and Espressif's on GitHub." % (" or ".join(places), "\n  ".join(missing)))
    return found


def model(fp, path, at=(0.0, 0.0, 0.0), scale=1.0, turn=(0.0, 0.0, 0.0)):
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = path
    m.m_Offset = pcbnew.VECTOR3D(*at)
    m.m_Scale = pcbnew.VECTOR3D(scale, scale, scale)
    m.m_Rotation = pcbnew.VECTOR3D(*turn)
    fp.Add3DModel(m)


def coloured(src, dst, rgb):
    """Copies a STEP file that holds one solid which no colour is tied to (a list of colours that nothing
    uses does not count), and ties this colour to the solid."""
    with open(src, errors="replace") as f:
        s = f.read()
    solid = re.search(r"#(\d+)\s*=\s*MANIFOLD_SOLID_BREP", s)
    context = re.search(r"ADVANCED_BREP_SHAPE_REPRESENTATION\s*\(\s*'[^']*'\s*,\s*\([^)]*\)\s*,\s*#(\d+)", s)
    end = s.rfind("ENDSEC;")
    if solid and context and end > 0 and "STYLED_ITEM" not in s:
        n = max(int(q) for q in re.findall(r"#(\d+)\s*=", s)) + 1
        lines = ("COLOUR_RGB('',%.3f,%.3f,%.3f)" % rgb, "FILL_AREA_STYLE_COLOUR('',#%d)" % n,
                 "FILL_AREA_STYLE('',(#%d))" % (n + 1), "SURFACE_STYLE_FILL_AREA(#%d)" % (n + 2),
                 "SURFACE_SIDE_STYLE('',(#%d))" % (n + 3), "SURFACE_STYLE_USAGE(.BOTH.,#%d)" % (n + 4),
                 "PRESENTATION_STYLE_ASSIGNMENT((#%d))" % (n + 5),
                 "STYLED_ITEM('',(#%d),#%s)" % (n + 6, solid.group(1)),
                 "MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(#%d),#%s)" % (n + 7, context.group(1)))
        s = s[:end] + "".join("#%d=%s;\n" % (n + k, line) for k, line in enumerate(lines)) + s[end:]
    with open(dst, "w") as f:
        f.write(s)


def middle(fp):
    """The middle of the body outline a library footprint draws on F.Fab, in its own coordinates."""
    lone = pcbnew.FootprintLoad(os.path.join(HERE, "wifimodem-card.pretty"), fp.GetFPID().GetUniStringLibItemName())
    xs, ys = [], []
    for g in lone.GraphicalItems():
        if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == pcbnew.F_Fab:
            b = g.GetBoundingBox()
            xs += [pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetRight())]
            ys += [pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetBottom())]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def main():
    args = sys.argv[1:]
    given = args[args.index("--models") + 1] if "--models" in args else None
    only = args[args.index("--only") + 1] if "--only" in args else None
    opening = "--open" in args
    board = pcbnew.LoadBoard(BOARD)
    where = locate(needed(board), given, "--fetch" in args)
    if opening:
        shutil.rmtree(VIEW, ignore_errors=True)
        os.makedirs(VIEW)
    work = VIEW if opening else tempfile.mkdtemp(prefix="card3d-")
    try:
        fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
        for fp in fps.values():             # KiCad's models, by their full paths
            models = fp.Models()
            for k in range(len(models)):    # by index: looping over them hands out copies
                name = models[k].m_Filename.split("/", 1)[-1]
                if name in where:
                    models[k].m_Filename = where[name]
        mid = middle(fps["U1"])
        drawn = {"J4": jack(), "D1": lamp(), "U1": chip(mid) + socket(mid), "J1": receptacle()}
        for ref in drawn:
            fps[ref].Models().clear()
        makers = []
        if os.path.exists(JACK_MODEL):
            path = os.path.join(work, "jack.stp")
            coloured(JACK_MODEL, path, GOLD)
            model(fps["J4"], path, (0, 0, JACK_TALL), turn=JACK_TURN)
            drawn["J4"] = []
            makers.append("the antenna jack")
        if os.path.exists(SOCKET_MODEL):    # its middle onto the footprint's; the model's y runs up the page
            path = os.path.join(work, "socket.stp")
            coloured(SOCKET_MODEL, path, SOCKET_BROWN)
            model(fps["U1"], path, (mid[0] - SOCKET_WIDE / 2, -mid[1] - SOCKET_WIDE / 2, SOCKET_HIGH))
            drawn["U1"] = chip(mid)
            makers.append("the PLCC socket")
        print("makers' own models:", ", ".join(makers) or "none here, so the jack and the socket are drawn")
        for ref, meshes in drawn.items():
            if meshes:
                path = os.path.join(work, ref + ".wrl")
                write_wrl(path, meshes)
                model(fps[ref], path)
        fps["U4"].Models().clear()
        model(fps["U4"], where[MODULE], MODULE_AT, MODULE_SCALE)
        for ref, name in CHIPS.items():
            model(fps[ref], where[name], (0, 0, CHIP_UP))
        copy = os.path.join(work, "wifimodem-card-3d.kicad_pcb")
        pcbnew.SaveBoard(copy, board)
        if opening:
            subprocess.Popen(("pcbnew", copy), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            print("started KiCad's board editor on 3dview/%s: View > 3D Viewer (Alt+3) shows the card"
                  % os.path.basename(copy))
            return
        for name, (w, h), how in VIEWS:
            if only and only not in name:
                continue
            out = os.path.join(HERE, name)
            r = subprocess.run(("kicad-cli", "pcb", "render", "-o", out, "-w", str(w), "-h", str(h), "--quality", "high",
                                "--background", "opaque") + how + (copy,), capture_output=True, text=True)
            if r.returncode or not os.path.exists(out):
                sys.exit("kicad-cli pcb render failed for %s:\n%s%s" % (name, r.stdout[-2000:], r.stderr[-2000:]))
            print("wrote", name)
    finally:
        if not opening:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
