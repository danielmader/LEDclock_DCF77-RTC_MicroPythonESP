"""Write perfboard DRC rules and net colours into a board's .kicad_pro / .kicad_prl.

Usage: project_settings.py <spec.json> <board.kicad_pro>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from net_colors import css, net_color_map  # noqa: E402

spec = json.load(open(sys.argv[1]))
pro = Path(sys.argv[2])
d = json.loads(pro.read_text() or "{}") if pro.is_file() else {}
d.setdefault("meta", {"filename": pro.name, "version": 3})
sev = d.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rule_severities", {})
sev.update({
    "tracks_crossing": "ignore",          # insulated wires on top may cross
    "courtyards_overlap": "warning",      # tight perfboard placement, parts under plugged modules
    "pth_inside_courtyard": "warning",
    "silk_overlap": "ignore", "silk_over_copper": "ignore", "silk_edge_clearance": "ignore",  # module outlines
    "holes_co_located": "warning",        # D1/D2 cathodes share one hole (as built)
})
colors = net_color_map(spec)
d.setdefault("net_settings", {})["net_colors"] = {n: css(c) for n, c in sorted(colors.items())}
pro.write_text(json.dumps(d, indent=2))

prl = pro.with_suffix(".kicad_prl")
p = json.loads(prl.read_text()) if prl.is_file() else {}
p.setdefault("board", {})["net_color_mode"] = 0  # 0 = tracks/pads in net colour, 1 = ratsnest only
prl.write_text(json.dumps(p, indent=2))
print(f"{pro.name}: {len(colors)} net colours, perfboard DRC rules")
