"""Build the LEDclock_DCF77-RTC-BAT schematic with kicad_mcp's sch_edit functions.

Usage: build_sch.py <schematic.kicad_sch> [all|A|B]
Env:   KICAD_SYMBOL_DIR (stock libs), KICAD10_SYMBOL_DIR (project dir with LEDclock.kicad_sym)
"""
import math
import sys
import uuid

from kicad_mcp import library, sch_edit, sexpr

_TEMPLATE = __import__("pathlib").Path(__file__).resolve().parent / "empty.kicad_sch"

SCH = sys.argv[1]
VARIANT = sys.argv[2] if len(sys.argv) > 2 else "all"
PROJECT = __import__("pathlib").Path(SCH).stem
BASE = __import__("pathlib").Path(SCH).resolve().parent


def _fresh_schematic(path):
    """Replace the schematic by an empty one, keeping its root UUID (stable sheet path)."""
    import re as _re
    import pathlib as _pl
    p = _pl.Path(path)
    root = None
    if p.is_file():
        m = _re.search(r"\(uuid \"?([0-9a-f-]{36})", p.read_text(encoding="utf-8"))
        root = m.group(1) if m else None
    root = root or str(uuid.uuid5(uuid.NAMESPACE_URL, f"ledclock/{PROJECT}/root"))
    t = _TEMPLATE.read_text(encoding="utf-8")
    t = _re.sub(r"\(uuid [0-9a-f-]{36}\)", f"(uuid {root})", t, count=1)
    p.write_text(t, encoding="utf-8")


_uuid_seq = __import__("itertools").count()


def _stable_uuid():
    """UUIDs from a counter instead of uuid4: a rerun with the same input writes the same file."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"ledclock/{PROJECT}/{next(_uuid_seq)}"))


sch_edit._new_uuid = _stable_uuid  # sch_edit creates every symbol, wire and label UUID through this
_fresh_schematic(SCH)
G = 2.54

placed = {}  # ref -> dict(lib_id, x, y, rot, pins{num: (x, y, outward_deg)})
pwr_count = {"#PWR": 0, "#FLG": 0}


def r2(v):
    return round(v, 3)


def place(lib_id, ref, value, x, y, rot=0, footprint=None):
    sch_edit.sch_add_symbol(SCH, lib_id, ref, value, x, y, rotation=rot, footprint=footprint, backup=False)
    pins = {}
    for p in library.get_pinout(lib_id, BASE)["pins"]:
        px, py, pa = (float(v) for v in p["position_mm"])
        a = math.radians(rot)
        lx = px * math.cos(a) - py * math.sin(a)
        ly = px * math.sin(a) + py * math.cos(a)
        # pin angle points from the connection point into the body; outward is opposite
        outward = (pa + rot + 180) % 360
        pins[p["number"]] = (r2(x + lx), r2(y - ly), outward)
    placed[ref] = {"lib_id": lib_id, "x": x, "y": y, "rot": rot, "pins": pins}
    return pins


def step(deg, dist):
    """Offset in schematic coordinates (y down) for a screen angle (0=right, 90=up)."""
    a = math.radians(deg)
    return r2(dist * math.cos(a)), r2(-dist * math.sin(a))


def wire(p0, p1):
    sch_edit.sch_add_wire(SCH, [list(p0), list(p1)], backup=False)


def stub(ref, num, length=2 * G):
    x, y, out = placed[ref]["pins"][num]
    dx, dy = step(out, length)
    q = (r2(x + dx), r2(y + dy))
    wire((x, y), q)
    return q, out


LABEL_ROT = {0: 0, 90: 90, 180: 180, 270: 270}


def label(ref, num, net, length=2 * G):
    q, out = stub(ref, num, length)
    sch_edit.sch_add_label(SCH, net, q[0], q[1], kind="local", rotation=LABEL_ROT[int(out)], backup=False)


POWER_DEFAULT = {"GND": 270, "+5V": 90, "+3V3": 90, "PWR_FLAG": 90}


def power_at(net, x, y, direction):
    prefix = "#FLG" if net == "PWR_FLAG" else "#PWR"
    pwr_count[prefix] += 1
    ref = f"{prefix}{pwr_count[prefix]:02d}"
    rot = (direction - POWER_DEFAULT[net]) % 360
    place(f"power:{net}", ref, net, x, y, rot=rot)
    placed[ref]["direction"] = direction
    return ref


def power(ref, num, net):
    q, out = stub(ref, num, G)
    power_at(net, q[0], q[1], int(out))


def nc(ref, num):
    x, y, _ = placed[ref]["pins"][num]
    sch_edit.sch_add_no_connect(SCH, x, y, backup=False)


def connect(ref, mapping, all_pins=True, label_len=2 * G):
    """mapping: pin -> net name; pins not listed get a no-connect marker."""
    for num in placed[ref]["pins"]:
        net = mapping.get(num)
        if net is None:
            if all_pins:
                nc(ref, num)
        elif net in ("GND", "+5V", "+3V3"):
            power(ref, num, net)
        else:
            label(ref, num, net, label_len)


texts = []


def text(s, x, y, size=1.27, bold=False):
    texts.append((s, x, y, size, bold))


FP_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
FP_D = "Diode_THT:D_DO-35_SOD27_P10.16mm_Horizontal"


def fp_socket(n):
    return f"Connector_PinSocket_2.54mm:PinSocket_1x{n:02d}_P2.54mm_Vertical"


A = VARIANT in ("all", "A")
B = VARIANT in ("all", "B")
dyB = 0.0 if A else -88.9  # board B alone: draw it at the top

# ---------------------------------------------------------------- Variant A
if A:
    text("Variante A: NodeMCU-32S (ESP-WROOM-32, 38 Pin)", 25.4, 33.02, 2.0, True)
    text("Firmware: src/board_esp-wroom-32.json", 25.4, 37.084)
    text("GPIO0 (MAX7219_OFF) ist Strapping-Pin: beim Booten nicht auf LOW ziehen.", 25.4, 40.64)
    place("LEDclock:NodeMCU-32S", "U1", "NodeMCU-32S", 88.9, 78.74, footprint="LEDclock:NodeMCU-32S_Socket")
    connect("U1", {"1": "+3V3", "3": "TEMT6000_ADC", "14": "GND", "15": "DCF77_SIG", "19": "+5V",
                   "20": "GND", "21": "SDA", "22": "SCL", "26": "GND", "27": "MOSI", "28": "CS",
                   "29": "SCLK", "33": "MAX7219_OFF"})
    for ref, net, x in (("R1", "SDA", 134.62), ("R2", "SCL", 144.78)):
        place("Device:R", ref, "10k", x, 66.04, footprint=FP_R)
        power(ref, "1", "+3V3")
        label(ref, "2", net)
    text("I2C-Pull-ups" + (" Variante A" if B else ""), 129.54, 50.8)

# ---------------------------------------------------------------- Variant B
if B:
    text("Variante B: ESP32-S3-DevKitC-1 (ESP32-S3-WROOM-1 N16R8, 44 Pin)", 25.4, 129.54 + dyB, 2.0, True)
    text("Firmware: src/board_esp32-s3-wroom-1.json", 25.4, 133.604 + dyB)
    text("GPIO35-37: Octal-PSRAM, nicht beschalten. GPIO19/20: native USB.", 25.4, 137.16 + dyB)
    place("LEDclock:ESP32-S3-DevKitC-1", "U2", "ESP32-S3-DevKitC-1", 88.9, 177.8 + dyB,
          footprint="LEDclock:ESP32-S3-DevKitC-1_Socket")
    u2 = {"1": "+3V3", "2": "+3V3", "4": "TEMT6000_ADC", "12": "SDA", "15": "SCL",
          "20": "DCF77_SIG", "21": "+5V", "22": "GND", "23": "GND", "24": "GND", "44": "GND",
          "39": "MOSI", "40": "CS", "41": "SCLK"}  # GPIO21 free: display off via MAX7219 shutdown register
    connect("U2", u2)
    for ref, net, x in (("R7", "SDA", 139.7), ("R6", "SCL", 149.86)):
        place("Device:R", ref, "10k", x, 165.1 + dyB, footprint=FP_R)
        power(ref, "1", "+3V3")
        label(ref, "2", net)
    text("I2C-Pull-ups" + (" Variante B" if A else ""), 134.62, 149.86 + dyB)

if A and B:
    text("Nur eine Variante bestuecken: U1 und U2 teilen sich alle Netze.", 25.4, 236.22, 1.5, True)
    text("Platinen: Board_ESP-WROOM-32/ und Board_ESP32-S3/ (je eigenes KiCad-Projekt).", 25.4, 240.284)
text("Alle Boards und Module sind gesteckt (Buchsenleisten auf Lochraster).", 25.4, 244.348 if A and B else 240.284)

# ---------------------------------------------------------------- RTC with battery backup
text("RTC mit Batteriepufferung", 182.88, 40.64, 2.0, True)
place("LEDclock:RV-8263-C8_Module", "IC1", "RV-8263-C8 Modul", 259.08, 71.12, footprint=fp_socket(8))
connect("IC1", {"4": "RTC_VDD", "1": "SDA", "2": "SCL", "7": "GND"})
place("Diode:BAT42", "D2", "BAT42", 200.66, 55.88, rot=180, footprint=FP_D)
power("D2", "2", "+3V3")
label("D2", "1", "RTC_VDD")
place("Diode:BAT42", "D1", "BAT42", 200.66, 66.04, rot=180, footprint=FP_D)
label("D1", "2", "VBAT")
label("D1", "1", "RTC_VDD")
place("Device:Battery_Cell", "BT1", "CR2032", 200.66, 86.36, footprint="LEDclock:BatteryHolder_CR2032_P20.32mm")
label("BT1", "1", "VBAT")
power("BT1", "2", "GND")

# ---------------------------------------------------------------- Plug-in modules
MAX_SUPPLY = "MAX_VCC" if A else "+5V"
# board B drives the 5 V MAX7219 through the level shifter U4; board A wires the 3.3 V signals directly
J4_DATA = ({"3": "MOSI_5V", "4": "CS_5V", "5": "SCLK_5V"} if B
           else {"3": "MOSI", "4": "CS", "5": "SCLK"})
text("Steckmodule (Buchsenleisten)", 335.28, 33.02, 2.0, True)
for ref, value, y, mapping in (
    ("J1", "DCF77", 48.26, {"1": "+5V", "2": "DCF77_SIG", "3": "GND"}),
    ("J2", "SHT31", 86.36, {"1": "+3V3", "2": "GND", "3": "SCL", "4": "SDA"}),
    ("J3", "TEMT6000", 124.46, {"1": "+3V3", "2": "GND", "3": "TEMT6000_ADC"}),
    ("J4", "MAX7219", 175.26, {"1": MAX_SUPPLY, "2": "GND", **J4_DATA}),
):
    n = len(mapping)
    place(f"Connector:Conn_01x{n:02d}_Socket", ref, value, 358.14, y, footprint=fp_socket(n))
    connect(ref, mapping, label_len=5 * G)

# ---------------------------------------------------------------- MAX7219 supply
if A:
    text("Schaltbare Versorgung MAX7219" + (" (nur Variante A)" if B else ""), 241.3, 157.48, 2.0, True)
    text("MAX7219_OFF steuert ueber R3 den ADJ-Pin von U3.", 241.3, 161.544)
    if B:
        text("Variante B: J4 Pin 1 und C1 direkt an +5V, U3/R3 entfallen.", 241.3, 165.608)
    place("Regulator_Linear:LM317_TO-220", "U3", "LM317", 264.16, 177.8, footprint="Package_TO_SOT_THT:TO-220-3_Vertical")
    power("U3", "3", "+5V")
    label("U3", "2", "MAX_VCC")
    place("Device:R", "R3", "1k1", 264.16, 195.58, footprint=FP_R)
    wire(placed["U3"]["pins"]["1"][:2], placed["R3"]["pins"]["1"][:2])
    label("R3", "2", "MAX7219_OFF")
else:
    text("Versorgung MAX7219", 241.3, 157.48, 2.0, True)
    text("Direkt an +5V (kein Abschalten, GPIO21 bleibt frei).", 241.3, 161.544)
place("Device:C", "C1", "10uF", 299.72, 185.42, footprint="LEDclock:C_P7.62mm")
if A:
    label("C1", "1", "MAX_VCC")
else:
    power("C1", "1", "+5V")
power("C1", "2", "GND")

# ---------------------------------------------------------------- Level shifter MAX7219 (board B)
if B:
    text("Pegelwandler MAX7219" + (" (nur Variante B)" if A else ""), 241.3, 106.68, 2.0, True)
    text("74HCT125 an 5 V: erkennt 3,3-V-Logik als HIGH (VIH min 2 V), gibt 5-V-Pegel aus.", 241.3, 110.744)
    if A:
        text("Variante A: J4 Pin 3-5 direkt an MOSI/CS/SCLK, U4/C2 entfallen.", 241.3, 114.808)
    place("LEDclock:74HCT125", "U4", "74HCT125", 264.16, 134.62, footprint="Package_DIP:DIP-14_W7.62mm")
    connect("U4", {"2": "CS", "3": "CS_5V", "5": "MOSI", "6": "MOSI_5V", "9": "SCLK", "8": "SCLK_5V",
                   "1": "GND", "4": "GND", "10": "GND", "12": "GND", "13": "GND", "7": "GND", "14": "+5V"})
    place("Device:C", "C2", "100nF", 299.72, 134.62, footprint="LEDclock:C_P5.08mm")
    power("C2", "1", "+5V")
    power("C2", "2", "GND")

# ---------------------------------------------------------------- Power flags
text("Power-Flags (ERC)", 182.88, 220.98, 1.5, True)
for i, net in enumerate(("+5V", "+3V3", "GND")):
    x, y = 187.96 + i * 12.7, 233.68
    power_at("PWR_FLAG", x, y, 90)
    power_at(net, x, y, 270)
x, y = 226.06, 233.68
power_at("PWR_FLAG", x, y, 90)
wire((x, y), (x, y + G))
sch_edit.sch_add_label(SCH, "RTC_VDD", x, y + G, kind="local", rotation=0, backup=False)

# ---------------------------------------------------------------- post-processing
sch, tree = sch_edit._load(SCH)


def q(s):
    return sexpr.Quoted(s)


def font(size, bold=False):
    f = ["font", ["size", str(size), str(size)]]
    if bold:
        f.append(["bold", "yes"])
    return f


root_uuid = sexpr.get_value(tree, "uuid")
for node in sexpr.get_all(tree, "symbol"):
    inst = sexpr.get_first(node, "instances")
    if inst:
        proj = sexpr.get_first(inst, "project")
        proj[1] = q(PROJECT)
        sexpr.get_first(proj, "path")[1] = q(f"/{root_uuid}")
    lib_id = str(sexpr.get_value(node, "lib_id"))
    ref_prop = sch_edit._get_property(node, "Reference")
    ref = str(ref_prop[2])
    val_prop = sch_edit._get_property(node, "Value")
    info = placed[ref]
    x, y = info["x"], info["y"]
    if lib_id.startswith("power:"):
        for key in ("in_bom", "on_board"):
            sexpr.get_first(node, key)[1] = "no"
        sexpr.get_first(ref_prop, "effects").append(["hide", "yes"])
        d = info["direction"]
        name = str(val_prop[2])
        if d in (90, 270):
            vx, vy = x, y + (-3.81 if d == 90 else 3.81)
            if name == "PWR_FLAG":
                vy = y + (-3.81 if d == 90 else 3.81)
        else:
            off = 3.3 + 0.65 * len(name)
            vx, vy = x + (off if d == 0 else -off), y
        sexpr.get_first(val_prop, "at")[1:4] = [str(r2(vx)), str(r2(vy)), "90" if info["rot"] in (90, 270) else "0"]
        continue
    # regular parts: put reference/value where the library suggests, relative to placement
    lib = library.get_symbol_node(lib_id, BASE)["node"]
    for prop_name, prop in (("Reference", ref_prop), ("Value", val_prop)):
        for lp in sexpr.get_all(lib, "property"):
            if str(lp[1]) == prop_name:
                at = sexpr.get_first(lp, "at")
                lx, ly, la = float(at[1]), float(at[2]), float(at[3])
                a = math.radians(info["rot"])
                rx = lx * math.cos(a) - ly * math.sin(a)
                ry = lx * math.sin(a) + ly * math.cos(a)
                ang = (la + info["rot"]) % 180
                sexpr.get_first(prop, "at")[1:4] = [str(r2(x + rx)), str(r2(y - ry)), str(int(ang))]

for node in sexpr.get_all(tree, "symbol"):
    rp = sch_edit._get_property(node, "Reference")
    if rp is not None and str(rp[2]) == "U3" and "U3" in placed:
        sexpr.get_first(rp, "at")[1:4] = ["264.16", "167.64", "0"]
        sexpr.get_first(sch_edit._get_property(node, "Value"), "at")[1:4] = ["264.16", "170.18", "0"]

# label justification as KiCad writes it
for node in sexpr.get_all(tree, "label"):
    rot = int(float(sexpr.get_first(node, "at")[3]))
    just = sexpr.get_first(sexpr.get_first(node, "effects"), "justify")
    just[1:] = ["right", "bottom"] if rot in (180, 270) else ["left", "bottom"]

for s, x, y, size, bold in texts:
    sch_edit._insert_node(tree, ["text", q(s), ["exclude_from_sim", "no"], ["at", str(x), str(y), "0"],
                                 ["effects", font(size, bold), ["justify", "left", "bottom"]],
                                 ["uuid", q(_stable_uuid())]])

paper = sexpr.get_first(tree, "paper")
paper[1] = q("A3")
tb = ["title_block", ["title", q("LEDclock DCF77-RTC-BAT")], ["date", q("2026-11-30")], ["rev", q("1.0")],
      ["comment", "1", q("Nach EasyEDA-Schaltplan vom 2026-08-01 (LEDclock_DCF77-RTC-BAT_Schematic_2026-08-01.pdf)")],
      ["comment", "2", q({"all": "Varianten: U1 ESP-WROOM-32 / U2 ESP32-S3-WROOM-1 N16R8",
                          "A": "Platine Variante A: NodeMCU-32S (ESP-WROOM-32)",
                          "B": "Platine Variante B: ESP32-S3-DevKitC-1 (N16R8)"}[VARIANT])]]
tree.insert(tree.index(paper) + 1, tb)

sch_edit._save(sch, tree, False, False, None)
print("parts:", len([r for r in placed if not r.startswith("#")]), "power:", pwr_count)
