"""Generate the project footprint library LEDclock.pretty (KiCad 10)."""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
P = 2.54


def text(kind, value, x, y, layer, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'(property "{kind}" "{value}" (at {x} {y} 0) (layer "{layer}"){h} '
            f'(effects (font (size 1 1) (thickness 0.15))))')


def rect(x0, y0, x1, y1, layer, width=0.12):
    return f'(fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {width}) (type solid)) (fill no) (layer "{layer}"))'


def circle(cx, cy, r, layer, width=0.12):
    return f'(fp_circle (center {cx} {cy}) (end {cx + r} {cy}) (stroke (width {width}) (type solid)) (fill no) (layer "{layer}"))'


def pad(num, x, y, square=False, size=1.7, drill=1.0):
    shape = "rect" if square else "circle"
    return (f'(pad "{num}" thru_hole {shape} (at {round(x, 3)} {round(y, 3)}) (size {size} {size}) '
            f'(drill {drill}) (layers "*.Cu" "*.Mask"))')


def footprint(name, descr, pads, graphics, ref_xy, val_xy, jumpers=None):
    jp = ""
    if jumpers:
        jp = "(jumper_pad_groups " + " ".join("(" + " ".join(f'"{n}"' for n in g) + ")" for g in jumpers) + ")"
    body = "\n  ".join([text("Reference", "REF**", *ref_xy, "F.SilkS"), text("Value", name, *val_xy, "F.Fab"),
                        text("Footprint", "", 0, 0, "F.Fab", True), text("Datasheet", "", 0, 0, "F.Fab", True)]
                       + ([jp] if jp else []) + graphics + pads)
    (OUT / f"{name}.kicad_mod").write_text(
        f'(footprint "{name}" (version 20260206) (generator "pcbnew") (generator_version "10.0")\n'
        f'  (layer "F.Cu") (descr "{descr}") (attr through_hole)\n  {body}\n  (embedded_fonts no)\n)\n',
        encoding="utf-8")


def devboard(name, descr, rows, cols_dx, left_numbers, right_numbers, jumpers):
    pads = [pad(n, 0, i * P, square=(n == "1")) for i, n in enumerate(left_numbers)]
    pads += [pad(n, cols_dx * P, i * P) for i, n in enumerate(right_numbers)]
    x0, y0, x1, y1 = -P, -P, (cols_dx + 1) * P, rows * P
    # the dev board sits above the perfboard: courtyards only around the two socket rows,
    # parts underneath the board are allowed
    yb = (rows - 1) * P
    g = [rect(x0, y0, x1, y1, "F.SilkS"), rect(x0, y0, x1, y1, "F.Fab", 0.1),
         rect(-1.52, -1.52, 1.52, yb + 1.52, "F.CrtYd", 0.05),
         rect(cols_dx * P - 1.52, -1.52, cols_dx * P + 1.52, yb + 1.52, "F.CrtYd", 0.05)]
    footprint(name, descr, pads, g, (cols_dx * P / 2, -P - 1.5), (cols_dx * P / 2, rows * P + 1.5), jumpers)


# NodeMCU-32S (ESP-WROOM-32): 2x19, rows 9 holes apart (22.86 mm), per board layout
devboard("NodeMCU-32S_Socket", "NodeMCU-32S / ESP32-DevKitC (ESP-WROOM-32) on 2x 1x19 sockets, 22.86 mm row spacing",
         19, 9, [str(n) for n in range(1, 20)], [str(n) for n in range(20, 39)], [["14", "20", "26"]])
# ESP32-S3-DevKitC-1: 2x22, rows 10 holes apart (25.4 mm); right row numbered 44 (top) .. 23 (bottom)
devboard("ESP32-S3-DevKitC-1_Socket", "ESP32-S3-DevKitC-1 (ESP32-S3-WROOM-1) on 2x 1x22 sockets, 25.4 mm row spacing",
         22, 10, [str(n) for n in range(1, 23)], [str(n) for n in range(44, 22, -1)], [["22", "23", "24", "44"], ["1", "2"]])

# CR2032 holder with two leads 8 holes apart (+ at top), body ~ 25 mm
footprint("BatteryHolder_CR2032_P20.32mm", "CR2032 coin cell holder, THT leads 20.32 mm apart (+ = pad 1)",
          [pad("1", 0, 0, square=True), pad("2", 0, 8 * P)],
          [circle(0, 4 * P, 5 * P, "F.SilkS"), circle(0, 4 * P, 5 * P, "F.Fab", 0.1),
           circle(0, 4 * P, 5 * P + 0.25, "F.CrtYd", 0.05),
           '(fp_text user "+" (at -1.8 0 0) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.18))))'],
          (3, 4 * P), (0, 4 * P + 2))

# capacitor, leads 3 holes apart
footprint("C_P7.62mm", "Capacitor, THT leads 7.62 mm apart (3 perfboard holes)",
          [pad("1", 0, 0, square=True), pad("2", 0, 3 * P)],
          [rect(-1.5, 0.9, 1.5, 3 * P - 0.9, "F.SilkS"), rect(-1.5, 0.9, 1.5, 3 * P - 0.9, "F.Fab", 0.1),
           rect(-1.6, -1.1, 1.6, 3 * P + 1.1, "F.CrtYd", 0.05)],
          (2.8, 1.5 * P), (-2.8, 1.5 * P))
# capacitor, leads 2 holes apart (100 nF ceramic)
footprint("C_P5.08mm", "Capacitor, THT leads 5.08 mm apart (2 perfboard holes)",
          [pad("1", 0, 0, square=True), pad("2", 0, 2 * P)],
          [rect(-1.3, 0.9, 1.3, 2 * P - 0.9, "F.SilkS"), rect(-1.3, 0.9, 1.3, 2 * P - 0.9, "F.Fab", 0.1),
           rect(-1.4, -1.1, 1.4, 2 * P + 1.1, "F.CrtYd", 0.05)],
          (2.5, P), (-2.5, P))
print("wrote", sorted(p.name for p in OUT.iterdir()))
