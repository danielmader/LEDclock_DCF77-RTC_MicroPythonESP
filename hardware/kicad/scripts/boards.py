"""Board definitions (pad positions in perfboard grid + schematic nets) and layout check.

Grid: (gx, gy) as in 'Board Layouts.svg', gx right, gy down, 1 unit = 2.54 mm.
"""
import json
import sys
from collections import defaultdict

U1_NETS = {1: "+3V3", 3: "TEMT6000_ADC", 14: "GND", 15: "DCF77_SIG", 19: "+5V", 20: "GND", 21: "SDA",
           22: "SCL", 26: "GND", 27: "MOSI", 28: "CS", 29: "SCLK", 33: "MAX7219_OFF"}
U2_NETS = {1: "+3V3", 2: "+3V3", 4: "TEMT6000_ADC", 12: "SDA", 15: "SCL", 20: "DCF77_SIG", 21: "+5V",
           22: "GND", 23: "GND", 24: "GND", 44: "GND", 39: "MOSI", 40: "CS", 41: "SCLK"}  # GPIO21 free: no display switch on this board


def common(bat_x, max_vcc):
    return [
        # ref, pad, (gx, gy), net
        ("J1", "1", (12, 30), "+5V"), ("J1", "2", (13, 30), "DCF77_SIG"), ("J1", "3", (14, 30), "GND"),
        ("J2", "1", (52, 31), "+3V3"), ("J2", "2", (52, 32), "GND"), ("J2", "3", (52, 33), "SCL"), ("J2", "4", (52, 34), "SDA"),
        ("J3", "1", (29, 5), "+3V3"), ("J3", "2", (28, 5), "GND"), ("J3", "3", (27, 5), "TEMT6000_ADC"),
        ("J4", "1", (52, 27), max_vcc), ("J4", "2", (52, 26), "GND"), ("J4", "3", (52, 25), "MOSI"),
        ("J4", "4", (52, 24), "CS"), ("J4", "5", (52, 23), "SCLK"),
        ("IC1", "1", (52, 11), "SDA"), ("IC1", "2", (52, 12), "SCL"), ("IC1", "3", (52, 13), None),
        ("IC1", "4", (52, 14), "RTC_VDD"), ("IC1", "5", (52, 15), None), ("IC1", "6", (52, 16), None),
        ("IC1", "7", (52, 17), "GND"), ("IC1", "8", (52, 18), None),
        ("BT1", "1", (bat_x, 24), "VBAT"), ("BT1", "2", (bat_x, 32), "GND"),
        ("D2", "2", (37, 10), "+3V3"), ("D2", "1", (37, 14), "RTC_VDD"),
        ("D1", "2", (37, 18), "VBAT"), ("D1", "1", (37, 14), "RTC_VDD"),
        ("C1", "1", (49, 27), max_vcc), ("C1", "2", (49, 30), "GND"),
    ]


def board_wroom():
    pads = common(42, "MAX_VCC")
    pads += [("U1", str(n), (23, 9 + n), U1_NETS.get(n)) for n in range(1, 20)]
    pads += [("U1", str(20 + k), (32, 10 + k), U1_NETS.get(20 + k)) for k in range(19)]
    pads += [("R1", "1", (26, 11), "+3V3"), ("R1", "2", (30, 11), "SDA"),
             ("R2", "1", (26, 12), "+3V3"), ("R2", "2", (30, 12), "SCL"),
             ("U3", "3", (35, 25), "+5V"), ("U3", "2", (35, 26), "MAX_VCC"), ("U3", "1", (35, 27), "LM317_ADJ"),
             ("R3", "2", (33, 23), "MAX7219_OFF"), ("R3", "1", (33, 27), "LM317_ADJ")]
    return pads


# 74HCT125 level shifter of board B (TI SCLS069G): 1A..4A in, 1Y..4Y out, OE active low.
# Channel 1 = CS, 2 = MOSI, 3 = SCLK; channel 4 unused (input and OE at GND, 4Y open).
U4_NETS = {1: "GND", 2: "CS", 3: "CS_5V", 4: "GND", 5: "MOSI", 6: "MOSI_5V", 7: "GND",
           8: "SCLK_5V", 9: "SCLK", 10: "GND", 11: None, 12: "GND", 13: "GND", 14: "+5V"}
TO_5V = {"MOSI": "MOSI_5V", "CS": "CS_5V", "SCLK": "SCLK_5V"}


def board_s3():
    # J4 gets the 5 V signals from the level shifter
    pads = [(r, n, pos, TO_5V.get(net, net) if r == "J4" else net) for r, n, pos, net in common(41, "+5V")]
    pads += [("U2", str(n), (22, 9 + n), U2_NETS.get(n)) for n in range(1, 23)]
    pads += [("U2", str(44 - k), (32, 10 + k), U2_NETS.get(44 - k)) for k in range(22)]
    pads += [("R7", "1", (27, 11), "+3V3"), ("R7", "2", (27, 15), "SDA"),
             ("R6", "1", (28, 11), "+3V3"), ("R6", "2", (28, 15), "SCL")]
    # U4 (DIP-14), top view: pins 1..7 left to right in row 19, pins 14..8 in row 16
    pads += [("U4", str(n), (39 + n, 19), U4_NETS[n]) for n in range(1, 8)]
    pads += [("U4", str(n), (54 - n, 16), U4_NETS[n]) for n in range(8, 15)]
    pads += [("C2", "1", (39, 16), "+5V"), ("C2", "2", (39, 18), "GND")]
    return pads


GRAPHIC_COLORS = {"#ff00ff"}  # resistor bodies drawn in the Lines layer
PALETTE = ["#ff6600", "#000000", "#ff0000", "#00ff00", "#ffff00", "#0000ff", "#00ffff", "#008000",
           "#008080", "#800080", "#ff00ff"]


def norm(c):
    c = c.lower()
    rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    best = min(PALETTE, key=lambda p: sum((a - int(p[i:i + 2], 16)) ** 2 for a, i in zip(rgb, (1, 3, 5))))
    return best


# pads connected inside a dev board / module (KiCad: jumper pad groups)
INTERNAL = {"U1": [["14", "20", "26"]], "U2": [["22", "23", "24", "44"], ["1", "2"]]}
BRIDGES = {"ESP-WROOM-32": [("R3", "2", "U1", "33")],
           # underside of U4: C2 to VCC and GND, then one zigzag wire across all GND/OE pins and 4A
           "ESP32-S3-WROOM-1": [("C2", "1", "U4", "14"), ("C2", "2", "U4", "1"), ("U4", "1", "U4", "13"),
                                ("U4", "13", "U4", "12"), ("U4", "12", "U4", "4"), ("U4", "4", "U4", "10"),
                                ("U4", "10", "U4", "7")]}


def wires_of(page):
    out = []
    for w in page["wires"]:
        if w["layer"] != "Lines":
            continue
        w = dict(w, color=norm(w["color"]))
        if w["color"] in GRAPHIC_COLORS and w["layer"] == "Lines" and len(w["pts"]) == 2 and \
                max(abs(w["pts"][0][0] - w["pts"][1][0]), abs(w["pts"][0][1] - w["pts"][1][1])) >= 3:
            continue
        out.append(w)
    return out


def holes_on(pts):
    """Integer grid points along a polyline (incl. 45 deg diagonals)."""
    holes = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = int(round(max(abs(x1 - x0), abs(y1 - y0)) * 10))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / max(n, 1)
            y = y0 + (y1 - y0) * i / max(n, 1)
            if abs(x - round(x)) < 0.02 and abs(y - round(y)) < 0.02:
                h = (round(x), round(y))
                if not holes or holes[-1] != h:
                    holes.append(h)
    return holes


def analyse(pads, wires, bridges=()):
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    pad_at = defaultdict(list)
    for ref, num, pos, net in pads:
        pad_at[pos].append((ref, num))
        find(("pad", ref, num))
    # pads sharing a hole are connected
    for pos, lst in pad_at.items():
        for a in lst[1:]:
            union(("pad",) + lst[0], ("pad",) + a)
    links = []
    wholes = []
    for i, w in enumerate(wires):
        hs = holes_on(w["pts"])
        wholes.append(hs)
        find(("wire", i))
    hole_owner = defaultdict(set)
    for i, hs in enumerate(wholes):
        for h in hs:
            hole_owner[h].add(i)
    # wire-wire: an end of one wire lies on the other (crossings are insulated)
    for i, w in enumerate(wires):
        for e in (tuple(map(round, w["pts"][0])), tuple(map(round, w["pts"][-1]))):
            for j in hole_owner.get(e, ()):
                if j != i and wires[j]["color"] == w["color"]:
                    union(("wire", i), ("wire", j))
    # wire-pad: endpoint on/next to a pad (8-neighbourhood, nearest wins);
    # pad orthogonally next to a hole on the wire path
    for i, w in enumerate(wires):
        hs = wholes[i]
        ends = [tuple(map(round, w["pts"][0])), tuple(map(round, w["pts"][-1]))]
        for k, e in enumerate(ends):
            nxt = tuple(map(round, w["pts"][1] if k == 0 else w["pts"][-2]))
            ext = (e[0] + (e[0] > nxt[0]) - (e[0] < nxt[0]), e[1] + (e[1] > nxt[1]) - (e[1] < nxt[1]))
            orth = [(e[0] + dx, e[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            diag = [(e[0] + dx, e[1] + dy) for dx in (-1, 1) for dy in (-1, 1)]
            if e in pad_at:
                p = e
            else:
                cands = [q for q in orth if q in pad_at]
                if len(cands) > 1 and ext in cands:
                    cands = [ext]
                if not cands:
                    cands = [q for q in diag if q in pad_at]
                if not cands:
                    continue
                p = cands[0]
            for ref, num in pad_at[p]:
                union(("wire", i), ("pad", ref, num))
                links.append((i, ref, num, "end", e, p))
    linked = {(l[1], l[2]) for l in links}
    for i, w in enumerate(wires):
        hs = wholes[i]
        ends = {tuple(map(round, w["pts"][0])), tuple(map(round, w["pts"][-1]))}
        # resistor lead next to the straight middle part of a wire
        for (x0, y0), (x1, y1) in zip(w["pts"], w["pts"][1:]):
            if x0 != x1 and y0 != y1:
                continue
            for h in holes_on([[x0, y0], [x1, y1]]):
                if h in ends:
                    continue
                for dx, dy in (((1, 0), (-1, 0)) if x0 == x1 else ((0, 1), (0, -1))):
                    p = (h[0] + dx, h[1] + dy)
                    for ref, num in pad_at.get(p, ()):
                        if ref.startswith("R") and (ref, num) not in linked:
                            union(("wire", i), ("pad", ref, num))
                            links.append((i, ref, num, "side", h, p))
        # battery contact directly under a wire
        for h in hs:
            for ref, num in pad_at.get(h, ()):
                if ref.startswith("BT") and (ref, num) not in linked:
                    union(("wire", i), ("pad", ref, num))
                    links.append((i, ref, num, "under", h, h))
        # wire bends right next to a pin
        for v in w["pts"][1:-1]:
            v = tuple(map(round, v))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p = (v[0] + dx, v[1] + dy)
                for ref, num in pad_at.get(p, ()):
                    if (ref, num) not in linked and not ref.startswith(("R", "D")):
                        union(("wire", i), ("pad", ref, num))
                        links.append((i, ref, num, "bend", v, p))
    for ref, grps in INTERNAL.items():
        for grp in grps:
            if any(r == ref for r, *_ in pads):
                for n in grp[1:]:
                    union(("pad", ref, grp[0]), ("pad", ref, n))
    for a, an, b, bn in bridges:
        union(("pad", a, an), ("pad", b, bn))
    groups = defaultdict(list)
    for ref, num, pos, net in pads:
        groups[find(("pad", ref, num))].append((ref, num, net))
    wire_net = {}
    for i in range(len(wires)):
        nets = {n for _, _, n in groups.get(find(("wire", i)), []) if n}
        wire_net[i] = nets.pop() if len(nets) == 1 else None
    analyse.wire_net = wire_net
    return groups, links, wholes


def report(name, pads, wires):
    groups, links, _ = analyse(pads, wires, BRIDGES[name])
    print(f"===== {name}")
    by_net = defaultdict(list)
    problems = 0
    for g, members in groups.items():
        nets = {n for _, _, n in members if n}
        if len(members) == 1 and not nets:
            continue
        if len(nets) > 1:
            problems += 1
            print("  SHORT/CONFLICT:", sorted(nets), [f"{r}.{p}({n})" for r, p, n in members])
        for n in nets:
            by_net[n].append(members)
        if not nets and len(members) > 1:
            print("  NC pins joined:", members)
    for net, gl in sorted(by_net.items()):
        if len(gl) > 1:
            problems += 1
            print(f"  OPEN {net}: {len(gl)} separate groups:",
                  [[f"{r}.{p}" for r, p, n in m] for m in gl])
    print("  problems:", problems)
    return links


if __name__ == "__main__":
    layout = json.load(open(sys.argv[1]))
    report("ESP-WROOM-32", board_wroom(), wires_of(layout["ESP-WROOM-32"]))
    report("ESP32-S3-WROOM-1", board_s3(), wires_of(layout["ESP32-S3-WROOM-1"]))
