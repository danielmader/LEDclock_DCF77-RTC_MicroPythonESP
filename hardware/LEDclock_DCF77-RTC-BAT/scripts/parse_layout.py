"""Extract wires and pin dots from 'Board Layouts.svg' (Inkscape, mm, 2.54 grid).

Output JSON: {page: {"wires": [{color, width, pts:[[gx,gy],...], layer}], "dots": [{color, gx, gy, group, layer}]}}
Grid coordinates: gx = x/2.54, gy = (y - page_y)/2.54 (y down, relative to page top-left).
"""
import json
import math
import re
import sys
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
LBL = "{http://www.inkscape.org/namespaces/inkscape}label"
XL = "{http://www.w3.org/1999/xlink}href"


def mat_mul(a, b):
    a0, a1, a2, a3, a4, a5 = a
    b0, b1, b2, b3, b4, b5 = b
    return (a0 * b0 + a2 * b1, a1 * b0 + a3 * b1, a0 * b2 + a2 * b3, a1 * b2 + a3 * b3,
            a0 * b4 + a2 * b5 + a4, a1 * b4 + a3 * b5 + a5)


def parse_transform(t):
    m = (1, 0, 0, 1, 0, 0)
    if not t:
        return m
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", t):
        v = [float(x) for x in re.split(r"[\s,]+", args.strip()) if x]
        if name == "translate":
            n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "matrix":
            n = tuple(v)
        elif name == "scale":
            n = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate":
            a = math.radians(v[0])
            c, s = math.cos(a), math.sin(a)
            r = (c, s, -s, c, 0, 0)
            if len(v) == 3:
                n = mat_mul(mat_mul((1, 0, 0, 1, v[1], v[2]), r), (1, 0, 0, 1, -v[1], -v[2]))
            else:
                n = r
        else:
            raise ValueError(name)
        m = mat_mul(m, n)
    return m


def apply(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def path_points(d):
    toks = re.findall(r"[MmLlHhVvZzCcSsQqTtAa]|-?\d*\.?\d+(?:e-?\d+)?", d)
    pts, i, cmd, x, y, start = [], 0, None, 0.0, 0.0, (0.0, 0.0)
    subpaths = []
    nargs = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
    while i < len(toks):
        t = toks[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                pts.append(start)
                x, y = start
                continue
        n = nargs[cmd.upper()]
        v = [float(a) for a in toks[i:i + n]]
        i += n
        rel = cmd.islower()
        C = cmd.upper()
        if C == "M":
            if pts:
                subpaths.append(pts)
            pts = []
            x, y = (x + v[0], y + v[1]) if rel else (v[0], v[1])
            start = (x, y)
            cmd = "l" if rel else "L"
        elif C == "L":
            x, y = (x + v[0], y + v[1]) if rel else (v[0], v[1])
        elif C == "H":
            x = x + v[0] if rel else v[0]
        elif C == "V":
            y = y + v[0] if rel else v[0]
        else:  # curves: keep end point only
            ex, ey = v[-2], v[-1]
            x, y = (x + ex, y + ey) if rel else (ex, ey)
        pts.append((x, y))
    if pts:
        subpaths.append(pts)
    return subpaths


def style_of(e):
    st = dict(kv.split(":", 1) for kv in (e.get("style") or "").split(";") if ":" in kv)
    for k in ("fill", "stroke", "stroke-width"):
        if e.get(k):
            st[k] = e.get(k)
    return st


root = ET.parse(sys.argv[1]).getroot()
ids = {e.get("id"): e for e in root.iter() if e.get("id")}
pages = [(e.get(LBL), float(e.get("y")), float(e.get("height")))
         for e in root.iter("{http://www.inkscape.org/namespaces/inkscape}page")]


def page_of(y):
    for name, py, ph in pages:
        if py - 1 <= y <= py + ph + 1:
            return name, py
    return None, None


out = {p[0]: {"wires": [], "dots": []} for p in pages}


def g(v):
    return round(v / 2.54, 2)


def walk(e, m, layer, group):
    tag = e.tag.replace(SVG, "")
    m = mat_mul(m, parse_transform(e.get("transform")))
    if tag == "g":
        if e.get("{http://www.inkscape.org/namespaces/inkscape}groupmode") == "layer":
            layer = e.get(LBL)
        group = e.get(LBL) or e.get("id") if tag == "g" and group is None else group
        for c in e:
            walk(c, m, layer, e.get("id") if layer else group)
        return
    if tag == "use":
        ref = ids.get((e.get(XL) or e.get("href") or "")[1:])
        if ref is not None:
            mm = mat_mul(m, (1, 0, 0, 1, float(e.get("x") or 0), float(e.get("y") or 0)))
            walk(ref, mm, layer, group)
        return
    st = style_of(e)
    if tag == "circle":
        x, y = apply(m, float(e.get("cx") or 0), float(e.get("cy") or 0))
        name, py = page_of(y)
        if name:
            out[name]["dots"].append({"color": st.get("fill"), "gx": g(x), "gy": g(y - py),
                                      "layer": layer, "group": group})
    elif tag in ("rect", "ellipse") and layer not in (None, "PCB"):
        if tag == "rect":
            x, y, w, h = (float(e.get(k) or 0) for k in ("x", "y", "width", "height"))
            corners = [apply(m, x, y), apply(m, x + w, y + h)]
        else:
            cx, cy, rx, ry = (float(e.get(k) or 0) for k in ("cx", "cy", "rx", "ry"))
            corners = [apply(m, cx - rx, cy - ry), apply(m, cx + rx, cy + ry)]
        name, py = page_of((corners[0][1] + corners[1][1]) / 2)
        if name:
            xs = sorted(c[0] for c in corners); ys = sorted(c[1] - py for c in corners)
            out[name].setdefault("shapes", []).append({"kind": tag, "layer": layer, "group": group,
                "fill": st.get("fill"), "x0": g(xs[0]), "y0": g(ys[0]), "x1": g(xs[1]), "y1": g(ys[1])})
    elif tag == "text" and layer not in (None, "PCB"):
        x, y = apply(m, float(e.get("x") or 0), float(e.get("y") or 0))
        name, py = page_of(y)
        txt = "".join(e.itertext()).strip()
        if name and txt:
            out[name].setdefault("texts", []).append({"text": txt, "layer": layer, "gx": g(x), "gy": g(y - py)})
    elif tag == "path" and layer in ("Lines", "MAX7219", "BAT", "DCF77"):
        for sp in path_points(e.get("d")):
            P = [apply(m, x, y) for x, y in sp]
            name, py = page_of(P[0][1])
            if name and st.get("stroke", "none") != "none":
                out[name]["wires"].append({"color": st.get("stroke"), "width": st.get("stroke-width"),
                                           "layer": layer, "group": group, "id": e.get("id"),
                                           "pts": [[g(x), g(y - py)] for x, y in P]})


for child in root:
    walk(child, (1, 0, 0, 1, 0, 0), None, None)
json.dump(out, open(sys.argv[2], "w"), indent=1)
for name, d in out.items():
    print(f"== {name}: {len(d['wires'])} wires, {len(d['dots'])} dots")
