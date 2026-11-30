"""Corrections to the ESP32-S3 layout (wires in grid coordinates) + a small grid router."""
import heapq
import json
import math
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from boards import board_s3, holes_on, norm, report, wires_of  # noqa: E402


def route(start, goal, blocked, avoid_bends_near, bounds=(1, 56, 1, 34), keepout=(), occ=None):
    occ = occ or {}
    """Dijkstra over perfboard holes (8-neighbourhood), penalising bends and diagonals."""
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    pq = [(0, start, None)]
    best = {(start, None): 0}
    prev = {}
    while pq:
        cost, node, d = heapq.heappop(pq)
        if node == goal:
            path = [node]
            key = (node, d)
            while key in prev:
                key = prev[key]
                path.append(key[0])
            return path[::-1]
        for nd in dirs:
            nxt = (node[0] + nd[0], node[1] + nd[1])
            if not (bounds[0] <= nxt[0] <= bounds[1] and bounds[2] <= nxt[1] <= bounds[3]):
                continue
            if nxt in blocked and nxt != goal:
                continue
            if any(math.dist(nxt, c) <= r for c, r in keepout):
                continue
            # occupied holes may only be crossed straight and at an angle to the existing wire
            if node in occ and d is not None and nd != d:
                continue
            if nxt in occ and nxt != goal:
                if any(nd == o or nd == (-o[0], -o[1]) for o in occ[nxt]):
                    continue
            c = cost + (2.5 if nd[0] and nd[1] else 1.0)
            if d is not None and nd != d:
                c += 3.0  # a bend
                if node in avoid_bends_near:
                    c += 50.0
            if c < best.get((nxt, nd), 1e9):
                best[(nxt, nd)] = c
                prev[(nxt, nd)] = (node, d)
                heapq.heappush(pq, (c, nxt, nd))
    raise RuntimeError(f"no route {start}->{goal}")


def simplify(path):
    pts = [list(path[0])]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            pts.append(list(b))
    pts.append(list(path[-1]))
    return pts


def fixed_s3_wires(layout):
    wires = wires_of(layout["ESP32-S3-WROOM-1"])
    out, notes = [], []
    for w in wires:
        p0, p1 = w["pts"][0], w["pts"][-1]
        if w["color"] == "#000000" and p0 == [33.0, 19.0]:
            notes.append("GND-Draht MAX7219/RTC begann neben GPIO38 (U2.35): jetzt von RTC-GND ueber MAX7219-GND bis SHT31-GND")
            out.append(dict(w, pts=[[51, 17], [51, 20], [53, 22], [53, 26], [53, 32]], fixed=True))
        elif w["color"] == "#ff6600" and p0 == [46.0, 14.0]:
            notes.append("SHT31-VCC hing am RTC_VDD-Draht (hinter den Dioden): jetzt +3V3 von der Anode D2")
            out.append(dict(w, pts=[[38, 10], [46, 10], [46, 31], [51, 31]], fixed=True))
        elif w["color"] == "#00ffff" and p0 == [33.0, 14.0]:
            notes.append("CS-Draht lief diagonal ueber das Anoden-Loetauge von D1 (37,18): jetzt erst waagerecht, Diagonale kreuzt die Diodenreihe bei (37,15)")
            out.append(dict(w, pts=[[33, 14], [36, 14], [45, 23], [50, 23], [51, 24]], fixed=True))
        elif p0 == [49.0, 27.0] and p1 == [50.0, 26.0]:
            notes.append("C1-Anschluss an den orangen Draht entfernt (C1 liegt jetzt an +5V)")
        else:
            out.append(w)
    # new +5V wire: ESP 5V0 (U2.21 at (22,30)) -> MAX7219 VCC (J4.1 at (52,27))
    pads = {pos for _, _, pos, _ in board_s3()}
    used = set()
    for w in out:
        used.update(tuple(map(round, p)) for p in w["pts"])  # ends and bends of existing wires
    near_pads = {(x + dx, y + dy) for x, y in pads for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    keepout = [((41, 28), 4.6)]  # coin cell holder
    occ = {}
    for w in out:
        for a, b in zip(w["pts"], w["pts"][1:]):
            d = (int((b[0] > a[0]) - (b[0] < a[0])), int((b[1] > a[1]) - (b[1] < a[1])))
            for h in holes_on([a, b]):
                occ.setdefault(h, set()).add(d)
    path = route((23, 30), (51, 27), pads | used, near_pads, keepout=keepout, occ=occ)
    red = simplify(path)
    out.append({"color": "#ff0000", "width": "1", "layer": "Lines", "group": None, "id": "fix-5V",
                "pts": red, "fixed": True})
    out.append({"color": "#ff0000", "width": "1", "layer": "Lines", "group": None, "id": "fix-C1",
                "pts": [[50, 27], [51, 27]], "fixed": True})
    notes.append(f"Neuer +5V-Draht von U2 5V0 zu MAX7219 VCC: {red}; C1 per Brücke angeschlossen")
    return out, notes


if __name__ == "__main__":  # usage: s3_fixes.py <layout.json>
    layout = json.load(open(sys.argv[1]))
    wires, notes = fixed_s3_wires(layout)
    print("\n".join(notes))
    report("ESP32-S3-WROOM-1", board_s3(), wires)
