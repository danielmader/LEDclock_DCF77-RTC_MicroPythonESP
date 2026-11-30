"""Combine layout (SVG), schematic netlist and fixes into a board spec for gen_pcb.py.

Usage: make_spec.py <layout.json> <variant A|B> <netlist.xml> <out spec.json>
"""
import json
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
ARGS = sys.argv[1:]
from boards import BRIDGES, analyse, board_s3, board_wroom, wires_of  # noqa: E402
from s3_fixes import fixed_s3_wires  # noqa: E402

layout = json.load(open(ARGS[0]))
variant = ARGS[1]
page = {"A": "ESP-WROOM-32", "B": "ESP32-S3-WROOM-1"}[variant]
pads = board_wroom() if variant == "A" else board_s3()
if variant == "A":
    wires, notes = wires_of(layout[page]), []
else:
    wires, notes = fixed_s3_wires(layout)

# --- schematic netlist
root = ET.parse(ARGS[2]).getroot()
comps = {}
for c in root.find("components"):
    comps[c.get("ref")] = {"ref": c.get("ref"), "value": c.findtext("value"), "footprint": c.findtext("footprint"),
                           "uuid": c.findtext("tstamps")}
sch_net = {}
RAW = {}
UNCONN = {}
for n in root.find("nets"):
    for node in n.findall("node"):
        raw = n.get("name")
        name = raw.lstrip("/")
        sch_net[(node.get("ref"), node.get("pin"))] = None if name.startswith("unconnected") else name
        RAW[name] = raw
        UNCONN[(node.get("ref"), node.get("pin"))] = raw.replace("/", "{slash}") if name.startswith("unconnected") else None

ALIAS = {"LM317_ADJ": "Net-(U3-ADJ)"}  # unnamed in the schematic (direct wire)
pads = [(r, n, pos, ALIAS.get(net, net)) for r, n, pos, net in pads]

# --- check: every layout pad has the schematic net
errors = []
for ref, num, pos, net in pads:
    if ref not in comps:
        errors.append(f"{ref} not in schematic")
        continue
    if sch_net.get((ref, num)) != net:
        errors.append(f"{ref}.{num}: layout {net} != schematic {sch_net.get((ref, num))}")
layout_refs = {r for r, *_ in pads}
errors += [f"{r} in schematic but not in layout" for r in comps if r not in layout_refs]
if errors:
    sys.exit("pad/net mismatch:\n  " + "\n  ".join(errors))

groups, links, wholes = analyse(pads, wires, BRIDGES[page])
wire_net = analyse.wire_net
bad = [i for i, n in wire_net.items() if n is None]
if bad:
    sys.exit(f"wires without a unique net: {bad}")

pad_pos = {(r, n): pos for r, n, pos, _ in pads}


def span(w):
    return max(max(abs(b[0] - a[0]), abs(b[1] - a[1])) for a, b in zip(w["pts"], w["pts"][1:]))


# wires spanning at most 2 holes per segment are solder bridges on the underside
layer = {i: ("B" if len(w["pts"]) == 2 and span(w) <= 2 else "F") for i, w in enumerate(wires)}
f_holes = {}
for i, hs in enumerate(wholes):
    if layer[i] == "F":
        for h in hs:
            f_holes.setdefault(h, set()).add(wire_net[i])
spec = {
    "variant": variant,
    "notes": notes,
    "components": [],
    "wires": [{"net": RAW[wire_net[i]], "color": w["color"], "pts": w["pts"], "layer": layer[i],
               "fixed": bool(w.get("fixed"))} for i, w in enumerate(wires)],
    "vias": [],
    "bridges": [],
    "shapes": [s for s in layout[page].get("shapes", []) if s["layer"] not in ("Lines",) and s["fill"] != "#ff00ff"],
    "texts": [t for t in layout[page].get("texts", []) if t["text"] not in ("10K", "1K1", "10u", "BAT42")],
    "antenna": [w["pts"] for w in layout[page]["wires"] if w["layer"] == "DCF77"],
}
for ref, c in comps.items():
    tp = {n: list(pos) for (r, n), pos in pad_pos.items() if r == ref}
    spec["components"].append(dict(c, pads=tp, nets={n: RAW.get(sch_net.get((ref, n))) or UNCONN.get((ref, n))
                                                      for n in tp}))

vias = {}
for i, ref, num, kind, h, p in links:
    net = RAW[wire_net[i]]
    if kind == "under" or tuple(h) == tuple(p):
        continue  # wire runs straight over/into the pad
    if layer[i] == "F":
        vias[tuple(h)] = net  # top wire ends in this hole
    spec["bridges"].append({"net": net, "from": list(h), "to": list(p), "kind": kind})
for i, w in enumerate(wires):  # bottom bridge ending on a top wire: the wire is soldered there
    if layer[i] == "B":
        for e in (tuple(map(round, w["pts"][0])), tuple(map(round, w["pts"][-1]))):
            if wire_net[i] in f_holes.get(e, ()) and e not in pad_pos.values():
                vias[e] = RAW[wire_net[i]]
for a, an, b, bn in BRIDGES[page]:
    spec["bridges"].append({"net": RAW[sch_net[(a, an)]], "from": list(pad_pos[(a, an)]), "to": list(pad_pos[(b, bn)]),
                            "kind": "pad-pad"})
spec["vias"] = [{"at": list(k), "net": v} for k, v in vias.items()]
json.dump(spec, open(ARGS[3], "w"), indent=1)
print(f"{page}: {len(spec['components'])} parts, {len(spec['wires'])} wires, {len(spec['vias'])} vias, "
      f"{len(spec['bridges'])} bridges; all {len(pads)} pads match the schematic")
for n in notes:
    print("  fix:", n)
