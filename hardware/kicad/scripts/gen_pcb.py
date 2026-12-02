"""Generate a perfboard .kicad_pcb from a board spec (runs with KiCad's pcbnew, e.g. inside the Flatpak).

Usage: gen_pcb.py <spec.json> <out.kicad_pcb> <project LEDclock.pretty dir> <stock footprint dir>

Model of the perfboard:
  * footprints at the hole positions of the board layout (2.54 mm grid)
  * insulated wires on top          -> tracks on F.Cu (0.5 mm)
  * wire end soldered in a hole     -> via (1.6/0.9 mm) = the hole the wire goes through
  * solder bridge on the underside  -> track on B.Cu (1.0 mm) from that hole to the pin
"""
import json
import sys

import pcbnew

spec = json.load(open(sys.argv[1]))
OUT, PROJ_LIB, STOCK = sys.argv[2], sys.argv[3], sys.argv[4]
P, OX, OY = 2.54, 20.0, 20.0


def mm(gx, gy):
    return pcbnew.VECTOR2I_MM(OX + gx * P, OY + gy * P)


pcbnew.KIID.SeedGenerator({"A": 1, "B": 2}[spec["variant"]])  # same UUIDs on every run
board = pcbnew.NewBoard(OUT)
nets = {}


def net(name):
    if not name:
        return None
    if name not in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
    return nets[name]


def lib_path(lib):
    return PROJ_LIB if lib == "LEDclock" else f"{STOCK}/{lib}.pretty"


# ---------------------------------------------------------------- footprints
for c in spec["components"]:
    lib, name = c["footprint"].split(":", 1)
    fp = pcbnew.FootprintLoad(lib_path(lib), name)
    if fp is None:
        sys.exit(f"footprint not found: {c['footprint']}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(c["ref"])
    fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
    target = {n: (OX + g[0] * P, OY + g[1] * P) for n, g in c["pads"].items()}
    nums = sorted(target, key=lambda n: (len(n), n))
    a = nums[0]
    b = next(n for n in nums[1:] if target[n] != target[a])
    placed = False
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        pos = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        va = (pcbnew.ToMM(pos[b].x - pos[a].x), pcbnew.ToMM(pos[b].y - pos[a].y))
        vt = (target[b][0] - target[a][0], target[b][1] - target[a][1])
        if abs(va[0] - vt[0]) < 0.01 and abs(va[1] - vt[1]) < 0.01:
            fp.SetPosition(pcbnew.VECTOR2I_MM(target[a][0] - pcbnew.ToMM(pos[a].x), target[a][1] - pcbnew.ToMM(pos[a].y)))
            placed = True
            break
    if not placed:
        sys.exit(f"{c['ref']}: no rotation matches the layout pads")
    for p in fp.Pads():
        n = p.GetNumber()
        t = target.get(n)
        if t is None:
            sys.exit(f"{c['ref']}.{n}: pad missing in layout")
        x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        if abs(x - t[0]) > 0.01 or abs(y - t[1]) > 0.01:
            sys.exit(f"{c['ref']}.{n}: pad at {x:.2f},{y:.2f} but layout {t}")
        ni = net(c["nets"].get(n))
        if ni:
            p.SetNet(ni)
    board.Add(fp)


# ---------------------------------------------------------------- copper
def track(p0, p1, layer, width, netname):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(mm(*p0))
    t.SetEnd(mm(*p1))
    t.SetLayer(layer)
    t.SetWidth(pcbnew.FromMM(width))
    t.SetNet(net(netname))
    board.Add(t)


for w in spec["wires"]:
    for p0, p1 in zip(w["pts"], w["pts"][1:]):
        if w.get("layer") == "B":
            track(p0, p1, pcbnew.B_Cu, 1.0, w["net"])
        else:
            track(p0, p1, pcbnew.F_Cu, 0.5, w["net"])
for v in spec["vias"]:
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(mm(*v["at"]))
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetDrill(pcbnew.FromMM(0.9))
    try:
        via.SetWidth(pcbnew.FromMM(1.6))
    except TypeError:
        via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(1.6))
    via.SetNet(net(v["net"]))
    board.Add(via)
for b in spec["bridges"]:
    track(b["from"], b["to"], pcbnew.B_Cu, 1.0, b["net"])


# ---------------------------------------------------------------- outline and graphics
def shape(kind, p0, p1, layer, width=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(kind)
    s.SetStart(p0)
    s.SetEnd(p1)
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    board.Add(s)


shape(pcbnew.SHAPE_T_RECT, mm(0, 0), mm(57, 35), pcbnew.Edge_Cuts, 0.1)
for s in spec["shapes"]:
    if s["layer"] in ("ESP32", "BAT") or s["fill"] == "#008000":
        continue  # drawn by the footprints
    if s["kind"] == "ellipse":
        cx, cy = (s["x0"] + s["x1"]) / 2, (s["y0"] + s["y1"]) / 2
        shape(pcbnew.SHAPE_T_CIRCLE, mm(cx, cy), mm(s["x1"], cy), pcbnew.F_SilkS)
    else:
        shape(pcbnew.SHAPE_T_RECT, mm(s["x0"], s["y0"]), mm(s["x1"], s["y1"]), pcbnew.F_SilkS)
for pts in spec["antenna"]:
    for p0, p1 in zip(pts, pts[1:]):
        shape(pcbnew.SHAPE_T_SEGMENT, mm(*p0), mm(*p1), pcbnew.F_SilkS, 0.3)
for t in spec["texts"]:
    if t["text"] in ("BAT",):
        continue
    txt = pcbnew.PCB_TEXT(board)
    txt.SetText(t["text"])
    txt.SetPosition(mm(t["gx"] + 0.2, t["gy"] - 0.3))
    txt.SetLayer(pcbnew.F_SilkS)
    txt.SetTextSize(pcbnew.VECTOR2I_MM(1.5, 1.5))
    txt.SetTextThickness(pcbnew.FromMM(0.2))
    txt.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    board.Add(txt)

tb = board.GetTitleBlock()
tb.SetTitle("LEDclock DCF77-RTC-BAT - Lochraster " + {"A": "Variante A (NodeMCU-32S)", "B": "Variante B (ESP32-S3)"}[spec["variant"]])
tb.SetDate("2026-11-30")
tb.SetRevision("1.0")
tb.SetComment(0, "F.Cu = isolierte Draehte oben, Via = Loch mit Drahtende, B.Cu = Loetbruecke unten")
tb.SetComment(1, "Nach 'Board Layouts.svg'")
board.Save(OUT)
print("saved", OUT, "footprints:", len(board.GetFootprints()), "tracks+vias:", len(board.GetTracks()), "nets:", len(nets))
