"""Colour wiring plan (SVG) of a perfboard, in the style of 'Board Layouts.svg'.

Usage: render_wiring.py <spec.json> <out.svg>
  thick lines  = insulated wires on top (net colour)
  dashed lines = solder bridges on the underside
  small rings  = hole in which a wire end is soldered
"""
import json
import sys
from html import escape

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from net_colors import net_color_map  # noqa: E402

spec = json.load(open(sys.argv[1]))
colors = net_color_map(spec)
P = 2.54
W, H = 57, 35                      # board size in holes
LEG_W = 64                          # legend column (mm)
out = []


def xy(g):
    return g[0] * P, g[1] * P


def line(pts, color, width, dash=None, opacity=1.0, cap="round"):
    d = " ".join(f"{x:.2f},{y:.2f}" for x, y in (xy(p) for p in pts))
    da = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
               f'stroke-linecap="{cap}" stroke-linejoin="round" opacity="{opacity}"{da}/>')


def circle(g, r, fill, stroke="none", sw=0.0):
    x, y = xy(g)
    out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def text(x, y, s, size=2.2, anchor="start", weight="normal", fill="#000"):
    out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-family="DejaVu Sans, sans-serif" font-size="{size}" '
               f'text-anchor="{anchor}" font-weight="{weight}" fill="{fill}">{escape(s)}</text>')


# board and holes
out.append(f'<rect x="0" y="0" width="{W * P}" height="{H * P}" fill="#ffccaa"/>')
for gx in range(1, W):
    for gy in range(1, H):
        circle((gx, gy), 0.45, "#ffffff")

# modules (outlines from the drawing), translucent
for s in spec["shapes"]:
    if s["fill"] == "#008000":
        continue
    if s["kind"] == "ellipse":
        cx, cy = (s["x0"] + s["x1"]) / 2 * P, (s["y0"] + s["y1"]) / 2 * P
        rx, ry = (s["x1"] - s["x0"]) / 2 * P, (s["y1"] - s["y0"]) / 2 * P
        out.append(f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" fill="#4d4d4d" opacity="0.45"/>')
    else:
        out.append(f'<rect x="{s["x0"] * P:.2f}" y="{s["y0"] * P:.2f}" width="{(s["x1"] - s["x0"]) * P:.2f}" '
                   f'height="{(s["y1"] - s["y0"]) * P:.2f}" fill="#4d4d4d" opacity="0.45"/>')
for pts in spec["antenna"]:
    line(pts, "#800080", 0.8)
for t in spec["texts"]:
    text(t["gx"] * P, t["gy"] * P - 0.4, t["text"], 3.0)

# two-lead parts lying on the board
for c in spec["components"]:
    if len(c["pads"]) != 2 or c["ref"].startswith(("BT",)):
        continue
    a, b = (c["pads"][n] for n in sorted(c["pads"]))
    kind = c["ref"][0]
    body = {"R": "#c000c0", "D": "#ff6600", "C": "#800080"}.get(kind, "#808080")
    line([a, b], body, 1.6 if kind == "R" else 1.2, opacity=0.85, cap="butt")
    mx, my = (a[0] + b[0]) / 2 * P, (a[1] + b[1]) / 2 * P
    vert = a[0] == b[0]
    text(mx + (1.4 if vert else 0), my + (0.8 if vert else -1.4), c["ref"] if vert else f'{c["ref"]} {c["value"]}', 1.8,
         "start" if vert else "middle")
    if kind == "D":  # cathode bar
        k = c["pads"]["1"]
        a2 = c["pads"]["2"]
        kx, ky = k[0] + (a2[0] - k[0]) * 0.25, k[1] + (a2[1] - k[1]) * 0.25
        bar = [[kx - 0.35, ky], [kx + 0.35, ky]] if vert else [[kx, ky - 0.35], [kx, ky + 0.35]]
        line(bar, "#000000", 0.5, cap="butt")

# solder bridges underneath (dashed), then wires on top
for b in spec["bridges"]:
    line([b["from"], b["to"]], colors.get(b["net"], "#888"), 0.7, dash="0.8,0.6")
for w in spec["wires"]:
    if w["layer"] == "B":
        line(w["pts"], colors[w["net"]], 0.7, dash="0.8,0.6")
for w in spec["wires"]:
    if w["layer"] == "F":
        line(w["pts"], "#ffffff", 1.25, opacity=0.6)          # light halo keeps crossings readable
        line(w["pts"], colors[w["net"]], 0.9)
for v in spec["vias"]:
    circle(v["at"], 0.55, "none", "#000000", 0.25)

# pins
for c in spec["components"]:
    for n, g in c["pads"].items():
        net = c["nets"].get(n)
        fill = colors.get(net, "#ffffff") if net and not net.startswith("unconnected") else "#ffffff"
        circle(g, 0.75, fill, "#000000", 0.2)

# axes
for gx in range(0, W, 5):
    text(gx * P, H * P + 3.2, str(gx), 2.0, "middle", fill="#555")
for gy in range(0, H, 5):
    text(-1.2, gy * P + 0.7, str(gy), 2.0, "end", fill="#555")

# legend
lx = W * P + 6
title = {"A": "Variante A: NodeMCU-32S (ESP-WROOM-32)", "B": "Variante B: ESP32-S3-DevKitC-1"}[spec["variant"]]
text(lx, 4, "LEDclock DCF77-RTC-BAT", 3.0, weight="bold")
text(lx, 8, title, 2.4)
y = 14
for net, c in sorted(colors.items(), key=lambda kv: kv[0].lstrip("/")):
    line([[(lx + 0.5) / P, (y - 0.8) / P], [(lx + 6) / P, (y - 0.8) / P]], c, 0.9)
    text(lx + 8, y, net.lstrip("/"), 2.3)
    y += 3.6
y += 2
line([[(lx + 0.5) / P, (y - 0.8) / P], [(lx + 6) / P, (y - 0.8) / P]], "#333", 0.9)
text(lx + 8, y, "Draht oben (isoliert)", 2.3)
y += 3.6
line([[(lx + 0.5) / P, (y - 0.8) / P], [(lx + 6) / P, (y - 0.8) / P]], "#333", 0.7, dash="0.8,0.6")
text(lx + 8, y, "Lötbrücke unten", 2.3)
y += 3.6
circle(((lx + 3.2) / P, (y - 0.8) / P), 0.55, "none", "#000", 0.25)
text(lx + 8, y, "Loch mit Drahtende", 2.3)
if spec.get("notes"):
    y += 6
    text(lx, y, "Korrekturen gegenüber dem Entwurf:", 2.3, weight="bold")
    for note in spec["notes"]:
        words, cur = note.split(), "- "
        for wd in words:
            if len(cur) + len(wd) > 44:
                y += 3.2
                text(lx, y, cur, 2.0)
                cur = "  "
            cur += wd + " "
        y += 3.2
        text(lx, y, cur, 2.0)
        y += 1.6

vw, vh = W * P + LEG_W + 10, max(H * P + 6, y + 4)
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{vw + 8:.1f}mm" height="{vh + 4:.1f}mm" '
       f'viewBox="-8 -4 {vw + 8:.2f} {vh + 4:.2f}">\n<rect x="-8" y="-4" width="{vw + 8:.2f}" height="{vh + 4:.2f}" fill="#ffffff"/>\n'
       + "\n".join(out) + "\n</svg>\n")
open(sys.argv[2], "w", encoding="utf-8").write(svg)
print("wrote", sys.argv[2], f"({len(colors)} net colours)")
