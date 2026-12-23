#!/usr/bin/env python3
"""Check the card schematic's netlist.

    python3 check_netlist.py [wifimodem-card.net]

Two checks on the netlist KiCad exports from the schematic:

1. Against the breadboard. Every wire in
   ../breadboard/breadboard-wiring.html (Phase 1, the build that works in
   the 486c) must be a connection on the card, the card must not join
   anything the breadboard keeps apart, and no slot, UART or glue-logic
   pin may be connected that the breadboard leaves open. The breadboard
   list uses the PLCC adapter's DIP leg numbers for U1; they are converted
   to the chip's own pin numbers here. The speaker wire and the status
   display's wires are not compared this way: the card puts parts of its
   own in those paths, and check 2 covers them.

2. The parts the card adds (regulator, module support, speaker network,
   display port, pull-ups), against the list written out below.

3. The pin names and numbers of the UART, the buffer and the ESP32 module,
   against the tables below. They were typed in from the datasheets
   separately from the symbols in gen_schematic.py, so a wrong pin number
   in a symbol shows up here.

gen_schematic.py runs this after every build.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BREADBOARD = os.path.join(HERE, "..", "breadboard", "breadboard-wiring.html")

# Dev board label on the breadboard -> what it is on the card
ESP = {"RX2": "IO16", "TX2": "IO17", "D19": "IO19", "D18": "IO18", "D34": "IO34", "D35": "IO35",
       "D27": "IO27", "D26": "IO26", "D25": "IO25"}
RAILS = {"+5V": "+5V", "GND": "GND", "3V3": "+3V3"}


def _table(text):
    """ "name number number, name number" -> {number: name}. A trailing "-" marks active low."""
    out = {}
    for item in text.replace("\n", " ").split(","):
        words = item.split()
        for n in words[1:]:
            assert n not in out, n
            out[n] = words[0]
    return out


# TL16C550C datasheet, FN package (PLCC-44)
U1_PINS = _table("""NC 1 12 23 34, D0 2, D1 3, D2 4, D3 5, D4 6, D5 7, D6 8, D7 9, RCLK 10, SIN 11, SOUT 13,
    CS0 14, CS1 15, CS2- 16, BAUDOUT- 17, XIN 18, XOUT 19, WR1- 20, WR2 21, VSS 22, RD1- 24, RD2 25,
    DDIS 26, TXRDY- 27, ADS- 28, A2 29, A1 30, A0 31, RXRDY- 32, INTRPT 33, OUT2- 35, RTS- 36, DTR- 37,
    OUT1- 38, MR 39, CTS- 40, DSR- 41, DCD- 42, RI- 43, VCC 44""")
# SN74LVC245A datasheet, 20-pin packages
U3_PINS = _table("""DIR 1, A1 2, A2 3, A3 4, A4 5, A5 6, A6 7, A7 8, A8 9, GND 10, B8 11, B7 12, B6 13, B5 14,
    B4 15, B3 16, B2 17, B1 18, OE- 19, VCC 20""")
# ESP32-WROOM-32E / 32UE datasheet v2.1, table 3
U4_PINS = _table("""GND 1 15 38 39, 3V3 2, EN 3, SENSOR_VP 4, SENSOR_VN 5, IO34 6, IO35 7, IO32 8, IO33 9,
    IO25 10, IO26 11, IO27 12, IO14 13, IO12 14, IO13 16, NC 17 18 19 20 21 22 32, IO15 23, IO2 24,
    IO0 25, IO4 26, IO16 27, IO17 28, IO5 29, IO18 30, IO19 31, IO21 33, RXD0 34, TXD0 35, IO22 36,
    IO23 37""")
PIN_TABLES = {"U1": U1_PINS, "U3": U3_PINS, "U4": U4_PINS}
WROOM = {name: n for n, name in U4_PINS.items() if name not in ("GND", "NC")}


def parse(text):
    """Minimal s-expression reader: nested lists of strings."""
    tokens = re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', text)
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\") if t.startswith('"') else t)
    return stack[0][0]


def load(path):
    tree = parse(open(path).read())
    net_of, names = {}, {}
    for block in tree[1:]:
        if isinstance(block, list) and block[0] == "nets":
            for net in block[1:]:
                name = ""
                for item in net[1:]:
                    if item[0] == "name":
                        name = item[1].lstrip("/")
                    elif item[0] == "node":
                        d = {k: v for k, v in item[1:]}
                        net_of[(d["ref"], d["pin"])] = name
                        # KiCad adds "_<pin>" to the name when a symbol repeats pin names
                        pin_name = d.get("pinfunction", "")
                        if pin_name.endswith("_" + d["pin"]):
                            pin_name = pin_name[:-len(d["pin"]) - 1]
                        m = re.match(r"~\{(.*)\}$", pin_name)        # a bar over the name: active low
                        names[(d["ref"], d["pin"])] = m.group(1) + "-" if m else pin_name
    return net_of, names


def breadboard_wires():
    html = open(BREADBOARD).read()
    rows = json.loads(re.search(r"const W = (\[.*?\n\]);", html, re.S).group(1))
    # Left out: the speaker wire (s1) and the status display's wires (group "disp"). On the card
    # both go through parts of their own, which check 2 covers.
    return [(r[0], r[3], r[4]) for r in rows
            if r[1] in ("both", "1") and r[3] and r[0] != "s1" and r[2] != "disp"]


def check(path):
    net_of, names = load(path)
    errors = []

    # 3. symbols against the datasheet tables (first, because the rest relies on the pin numbers)
    for ref, table in sorted(PIN_TABLES.items()):
        for n, want in sorted(table.items(), key=lambda kv: int(kv[0])):
            got = names.get((ref, n))
            if got != want:
                errors.append("%s pin %s is %s in the datasheet, %s in the schematic" % (
                    ref, n, want, "missing" if got is None else got))
        for (r, n) in sorted(names):
            if r == ref and n not in table:
                errors.append("%s has a pin %s that the datasheet does not" % (ref, n))

    def endpoint(s):
        if s in RAILS:
            return ("rail", RAILS[s])
        part, p = s.split(".")
        if part == "J":
            return ("J1", p)
        if part == "U1":                        # adapter DIP leg -> FN pin
            k = int(p)
            return ("U1", str(k + 1 + (k - 1) // 10))
        if part == "ESP":
            if p == "VIN":
                return ("U5", "3")              # the dev board's 5 V input is the regulator's on the card
            if p == "GND":
                return ("U4", "1")
            if p == "3V3":
                return ("U4", "2")
            return ("U4", WROOM[ESP[p]])
        return (part, p)

    def net(pin):
        return pin[1] if pin[0] == "rail" else net_of.get(pin)

    # 1a. every breadboard wire is a connection on the card
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    wires = breadboard_wires()
    for wid, a, b in wires:
        ea, eb = endpoint(a), endpoint(b)
        if net(ea) is None or net(eb) is None:
            errors.append("breadboard wire %s (%s - %s): pin missing from the netlist" % (wid, a, b))
        elif net(ea) != net(eb):
            errors.append("breadboard wire %s (%s - %s) is not connected: %s / %s" % (wid, a, b, net(ea), net(eb)))
        parent[find(ea)] = find(eb)
    # 1b. nothing the breadboard keeps apart is joined
    seen = {}
    for p in list(parent):
        if p[0] == "rail":
            continue
        g, n = find(p), net(p)
        if n in seen and seen[n][0] != g:
            errors.append("%s.%s and %s.%s share net %s but are separate on the breadboard" % (
                p[0], p[1], seen[n][1][0], seen[n][1][1], n))
        seen.setdefault(n, (g, p))
    # 1c. slot, UART and glue pins the breadboard leaves open are open here too
    extra = {("J1", "25"): "SPKDRV"}            # the speaker pin, wired through R1/C2 on the card
    for (ref, p), n in sorted(net_of.items()):
        if ref in ("J1", "U1", "U2", "U3") and (ref, p) not in parent:
            if (ref, p) in extra:
                if n != extra[(ref, p)]:
                    errors.append("%s.%s should be on %s, is on %s" % (ref, p, extra[(ref, p)], n))
            elif sum(1 for v in net_of.values() if v == n) != 1:
                errors.append("%s.%s is open on the breadboard but is on net %s here" % (ref, p, n))

    # 2. what the card adds
    def on(netname, *pins):
        for ref, p in pins:
            if net_of.get((ref, str(p))) != netname:
                errors.append("%s.%s should be on %s, is on %s" % (ref, p, netname, net_of.get((ref, str(p)))))

    def same(*pins):
        nets = {net_of.get((r, str(p))) for r, p in pins}
        if len(nets) != 1 or None in nets:
            errors.append("%s should be one net: %s" % (" ".join("%s.%s" % x for x in pins), sorted(map(str, nets))))
        return nets.pop() if len(nets) == 1 else None

    def across(ref, a, b):
        """A two-pin part with no polarity sits between nets a and b."""
        got = sorted(str(net_of.get((ref, p))) for p in ("1", "2"))
        if got != sorted([a, b]):
            errors.append("%s should sit between %s and %s, sits between %s and %s" % (ref, a, b, got[0], got[1]))

    def alone(ref, p):
        n = net_of.get((ref, str(p)))
        if n is None or sum(1 for v in net_of.values() if v == n) != 1:
            errors.append("%s.%s should be unconnected, is on %s" % (ref, p, n))

    u4 = lambda name: ("U4", WROOM[name])
    # supplies
    on("+5V", ("U5", 3), ("C6", 1))
    on("GND", ("U5", 1), ("C6", 2), ("C7", 2), ("U4", 1), ("U4", 15), ("U4", 38), ("U4", 39), ("J2", 1), ("J3", 4))
    on("+3V3", ("U5", 2), ("C7", 1), ("U4", 2), ("U3", 20), ("U3", 1), ("RN1", 1), ("J2", 2))
    for ref in ("C3", "C4", "C10"):
        across(ref, "+5V", "GND")
    for ref in ("C5", "C8"):
        across(ref, "+3V3", "GND")
    # speaker: IO25 - R1 - C2 - slot pin 25, C1 from the middle to ground
    dac = same(u4("IO25"))
    mid = [n for n in (net_of[("R1", "1")], net_of[("R1", "2")]) if n != dac]
    if len(mid) != 1:
        errors.append("R1 is not between IO25 and the filter node")
    else:
        across("R1", dac, mid[0])
        across("C1", mid[0], "GND")
        across("C2", mid[0], "SPKDRV")
    on("SPKDRV", ("J1", 25))
    # module support
    on("EN", u4("EN"), ("RN1", 6), ("J3", 1))
    across("C9", "EN", "GND")
    across("SW1", "EN", "GND")
    on("IO0", u4("IO0"), ("RN1", 7), ("J3", 6))
    across("SW2", "IO0", "GND")
    on("TXD0", u4("TXD0"), ("J3", 3))
    on("RXD0", u4("RXD0"))
    across("R8", "RXD0", net_of[("J3", "5")])
    across("JP1", "+5V", net_of[("J3", "2")])
    if net_of[("J3", "2")] == "+5V" or net_of[("J3", "5")] == "RXD0":
        errors.append("J3 pin 2 or 5 bypasses JP1 or R8")
    # pull-ups on the UART inputs the ESP32 drives
    for p, u1 in ((2, 11), (3, 40), (4, 42), (5, 43)):
        same(("RN1", p), ("U1", u1))
    # antenna: J5's centre contact to J4's and to nothing else, both shells to ground
    on("ANT", ("J4", 1), ("J5", 1))
    if sum(1 for v in net_of.values() if v == "ANT") != 2:
        errors.append("ANT should join J4.1 and J5.1 and nothing else")
    on("GND", ("J4", 2), ("J5", 2))
    # status lamp: IO2 - R9 - D1 pin 3 as the WiFi light, IO32 - R10 - pin 1, IO33 - R11 - pin 4,
    # the common cathode (pin 2) to ground
    for io, res, lead in (("IO2", "R9", 3), ("IO32", "R10", 1), ("IO33", "R11", 4)):
        across(res, net_of[u4(io)], net_of[("D1", str(lead))])
        for end in (u4(io), ("D1", lead)):
            n = net_of[(end[0], str(end[1]))]
            if sum(1 for v in net_of.values() if v == n) != 2:
                errors.append("%s.%s should reach %s and nothing else" % (end[0], end[1], res))
    on("GND", ("D1", 2))
    # display port: J2 in the OLED module's pin order (1 GND, 2 VCC, 3 SCL, 4 SDA),
    # each line pulled up and behind its series resistor
    for sig, gpio, pull, series, j2 in (("SDA", "IO21", "R4", "R2", 4), ("SCL", "IO22", "R5", "R3", 3)):
        on(sig, u4(gpio))
        across(pull, sig, "+3V3")
        port = net_of[("J2", str(j2))]
        across(series, sig, port)
        if port in (sig, "+3V3", "GND"):
            errors.append("J2.%d is not behind its series resistor" % j2)
        if sum(1 for v in net_of.values() if v == port) != 2:
            errors.append("J2.%d should reach its series resistor and nothing else" % j2)
    # pins that must stay open
    for p in (17, 18, 19, 20, 21, 22, 32):
        alone("U4", p)
    for name in ("SENSOR_VP", "SENSOR_VN", "IO14", "IO12", "IO13", "IO15", "IO4", "IO5", "IO23"):
        alone(*u4(name))
    for p in (1, 12, 23, 34):
        alone("U1", p)

    nets = len(set(net_of.values()))
    if errors:
        print("netlist check FAILED (%d problems):" % len(errors))
        for e in errors:
            print("  -", e)
    else:
        print("netlist check passed: %d breadboard wires found on the card, nothing extra on the slot, "
              "UART or glue pins, the added parts as listed, and %d pin names match the datasheet tables "
              "(%d pins, %d nets)" % (len(wires), sum(len(t) for t in PIN_TABLES.values()), len(net_of), nets))
    return not errors


if __name__ == "__main__":
    sys.exit(0 if check(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "wifimodem-card.net")) else 1)
