"""One colour per net, derived from the wire colours of 'Board Layouts.svg'.

Usage: net_colors.py <spec.json> <board.kicad_pro>
Writes net_settings.net_colors into the .kicad_pro and switches the PCB editor to
"net colours for everything" in the .kicad_prl, so tracks show up in their wire colour.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

# used when two nets share a colour in the drawing (e.g. +3V3, RTC_VDD and VBAT are all orange)
FALLBACK = ["#a0522d", "#ff69b4", "#808000", "#000080", "#00a0a0", "#c08000", "#606060"]


def wire_len(pts):
    return sum(max(abs(b[0] - a[0]), abs(b[1] - a[1])) for a, b in zip(pts, pts[1:]))


def net_color_map(spec):
    votes = defaultdict(Counter)
    for w in spec["wires"]:
        votes[w["net"]][w["color"]] += wire_len(w["pts"])
    colors, taken = {}, set()
    # level-shifted nets (MOSI_5V ...) choose last, so adding them leaves the colours of all
    # other nets as they were; they get a fallback colour when their drawn colour is taken
    for net in sorted(votes, key=lambda n: (n.endswith("_5V"), -sum(votes[n].values()))):
        for color, _ in votes[net].most_common():
            if color not in taken:
                break
        else:
            color = next(c for c in FALLBACK if c not in taken)
        colors[net] = color
        taken.add(color)
    for b in spec["bridges"]:  # nets that only have solder bridges
        if b["net"] not in colors:
            colors[b["net"]] = next(c for c in FALLBACK if c not in taken)
            taken.add(colors[b["net"]])
    return colors


def css(hex_color, on_dark=True):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    if on_dark and max(r, g, b) < 60:  # black GND would vanish on KiCad's dark canvas
        r = g = b = 170
    return f"rgb({r}, {g}, {b})"


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    pro = Path(sys.argv[2])
    colors = net_color_map(spec)
    d = json.loads(pro.read_text() or "{}")
    d.setdefault("net_settings", {})["net_colors"] = {n: css(c) for n, c in sorted(colors.items())}
    pro.write_text(json.dumps(d, indent=2))
    prl = pro.with_suffix(".kicad_prl")
    p = json.loads(prl.read_text()) if prl.is_file() else {}
    p.setdefault("board", {})["net_color_mode"] = 0  # 0 = all items in net colour, 1 = ratsnest only
    prl.write_text(json.dumps(p, indent=2))
    print(pro.name, ", ".join(f"{n}={c}" for n, c in sorted(colors.items())))
