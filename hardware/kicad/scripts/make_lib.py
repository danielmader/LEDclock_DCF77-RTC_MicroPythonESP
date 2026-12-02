"""Generate the project symbol library LEDclock.kicad_sym (KiCad 10 format)."""
import sys
from pathlib import Path

OUT = Path(sys.argv[1])

FONT = "(effects (font (size 1.27 1.27)))"
FONT_HIDE = "(hide yes) (effects (font (size 1.27 1.27)))"


def prop(name, value, x, y, hide=False):
    return f'(property "{name}" "{value}" (at {x} {y} 0) {FONT_HIDE if hide else FONT})'


def pin(ptype, x, y, angle, name, number, length=5.08):
    return (f'(pin {ptype} line (at {x} {y} {angle}) (length {length}) '
            f'(name "{name}" {FONT}) (number "{number}" {FONT}))')


def symbol(name, ref, value, desc, keywords, left, right, half_w=12.7, pin_len=5.08, fp="", datasheet=""):
    """left/right: lists of (number, name, type) top-to-bottom; None = gap."""
    n = max(len(left), len(right))
    top = 2.54 * (n // 2)
    bottom = top - 2.54 * (n - 1)
    pins = []
    for side, rows in ((-1, left), (1, right)):
        for i, row in enumerate(rows):
            if row is None:
                continue
            num, pname, ptype = row
            y = round(top - 2.54 * i, 2)
            x = round(side * (half_w + pin_len), 2)
            pins.append(pin(ptype, x, y, 0 if side < 0 else 180, pname, num, pin_len))
    rect = (f"(rectangle (start {-half_w} {round(top + 2.54, 2)}) (end {half_w} {round(bottom - 2.54, 2)}) "
            "(stroke (width 0.254) (type default)) (fill (type background)))")
    return f"""(symbol "{name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
  {prop("Reference", ref, 0, round(top + 3.81, 2))}
  {prop("Value", value, 0, round(bottom - 3.81, 2))}
  {prop("Footprint", fp, 0, 0, True)}
  {prop("Datasheet", datasheet, 0, 0, True)}
  {prop("Description", desc, 0, 0, True)}
  {prop("ki_keywords", keywords, 0, 0, True)}
  (symbol "{name}_0_1" {rect})
  (symbol "{name}_1_1" {' '.join(pins)})
  (embedded_fonts no))"""


B, I, P, NC = "bidirectional", "input", "passive", "no_connect"

# ESP32-DevKitC V4 (ESP-WROOM-32), 2x19, order = header J2 / J3 top to bottom
devkitc_left = [("1", "3V3", P), ("2", "EN", I), ("3", "GPIO36/VP", I), ("4", "GPIO39/VN", I),
                ("5", "GPIO34", I), ("6", "GPIO35", I), ("7", "GPIO32", B), ("8", "GPIO33", B),
                ("9", "GPIO25", B), ("10", "GPIO26", B), ("11", "GPIO27", B), ("12", "GPIO14", B),
                ("13", "GPIO12", B), ("14", "GND", P), ("15", "GPIO13", B), ("16", "SD2/GPIO9", B),
                ("17", "SD3/GPIO10", B), ("18", "CMD/GPIO11", B), ("19", "5V", P)]
devkitc_right = [("20", "GND", P), ("21", "GPIO23", B), ("22", "GPIO22", B), ("23", "TX/GPIO1", B),
                 ("24", "RX/GPIO3", B), ("25", "GPIO21", B), ("26", "GND", P), ("27", "GPIO19", B),
                 ("28", "GPIO18", B), ("29", "GPIO5", B), ("30", "GPIO17", B), ("31", "GPIO16", B),
                 ("32", "GPIO4", B), ("33", "BOOT/GPIO0", B), ("34", "GPIO2", B), ("35", "GPIO15", B),
                 ("36", "SD1/GPIO8", B), ("37", "SD0/GPIO7", B), ("38", "CLK/GPIO6", B)]

# ESP32-S3-DevKitC-1 (ESP32-S3-WROOM-1), 2x22, order = header J1 / J3 top to bottom
s3_left = [("1", "3V3", P), ("2", "3V3", P), ("3", "RST", I), ("4", "GPIO4", B), ("5", "GPIO5", B),
           ("6", "GPIO6", B), ("7", "GPIO7", B), ("8", "GPIO15", B), ("9", "GPIO16", B),
           ("10", "GPIO17", B), ("11", "GPIO18", B), ("12", "GPIO8", B), ("13", "GPIO3", B),
           ("14", "GPIO46", B), ("15", "GPIO9", B), ("16", "GPIO10", B), ("17", "GPIO11", B),
           ("18", "GPIO12", B), ("19", "GPIO13", B), ("20", "GPIO14", B), ("21", "5V", P), ("22", "GND", P)]
s3_right = [("44", "GND", P), ("43", "TX/GPIO43", B), ("42", "RX/GPIO44", B), ("41", "GPIO1", B),
            ("40", "GPIO2", B), ("39", "GPIO42", B), ("38", "GPIO41", B), ("37", "GPIO40", B),
            ("36", "GPIO39", B), ("35", "GPIO38", B), ("34", "GPIO37", B), ("33", "GPIO36", B),
            ("32", "GPIO35", B), ("31", "BOOT/GPIO0", B), ("30", "GPIO45", B), ("29", "GPIO48", B),
            ("28", "GPIO47", B), ("27", "GPIO21", B), ("26", "USB_D+/GPIO20", B), ("25", "USB_D-/GPIO19", B),
            ("24", "GND", P), ("23", "GND", P)]

# RV-8263-C8 breakout module, 1x08 socket; order taken from the board layouts
rtcmod_left = [("4", "VDD", "power_in"), ("1", "SDA", B), ("2", "SCL", I), ("3", "NC", NC), ("5", "NC", NC),
               ("6", "NC", NC), ("8", "NC", NC)]
rtcmod_right = [None, None, None, None, None, None, ("7", "GND", "power_in")]

# Micro Crystal RV-8263-C8 (pin numbers as in the EasyEDA schematic)
rtc_left = [("5", "VDD", "power_in"), ("8", "SCL", I), ("1", "SDA", B), ("2", "CLKOE", I), ("6", "NC", NC)]
rtc_right = [("7", "CLKOUT", "output"), ("3", "~{INT}", "open_collector"), None, None, ("4", "VSS", "power_in")]

# 74HCT125 quad buffer, 3-state outputs; pinout from TI SCLS069G (DIP-14), one unit for the perfboard
hct125_left = [("2", "1A", I), ("5", "2A", I), ("9", "3A", I), ("12", "4A", I), None, ("1", "~{1OE}", I),
               ("4", "~{2OE}", I), ("10", "~{3OE}", I), ("13", "~{4OE}", I), ("7", "GND", "power_in")]
hct125_right = [("3", "1Y", "tri_state"), ("6", "2Y", "tri_state"), ("8", "3Y", "tri_state"),
                ("11", "4Y", "tri_state"), None, None, None, None, None, ("14", "VCC", "power_in")]

symbols = [
    symbol("NodeMCU-32S", "U", "NodeMCU-32S", "NodeMCU-32S / ESP32-DevKitC devboard (ESP-WROOM-32), 2x19 pins, plugged into sockets",
           "ESP32 devkit NodeMCU ESP-WROOM-32", devkitc_left, devkitc_right, half_w=12.7, fp="LEDclock:NodeMCU-32S_Socket",
           datasheet="https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/"),
    symbol("ESP32-S3-DevKitC-1", "U", "ESP32-S3-DevKitC-1", "ESP32-S3-DevKitC-1 devboard (ESP32-S3-WROOM-1), 2x22 pins, plugged into sockets",
           "ESP32-S3 devkit WROOM-1", s3_left, s3_right, half_w=15.24, fp="LEDclock:ESP32-S3-DevKitC-1_Socket",
           datasheet="https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/"),
    symbol("RV-8263-C8", "IC", "RV-8263-C8", "Micro Crystal RV-8263-C8 real-time clock, I2C",
           "RTC I2C Micro Crystal", rtc_left, rtc_right, half_w=7.62, pin_len=2.54,
           datasheet="https://www.microcrystal.com/fileadmin/Media/Products/RTC/App.Manual/RV-8263-C8_App-Manual.pdf"),
    symbol("RV-8263-C8_Module", "IC", "RV-8263-C8 Modul", "RV-8263-C8 RTC breakout module on a 1x08 socket (pin order per board layout; unused pins not identified)",
           "RTC I2C module", rtcmod_left, rtcmod_right, half_w=7.62, pin_len=2.54,
           fp="Connector_PinSocket_2.54mm:PinSocket_1x08_P2.54mm_Vertical"),
    symbol("74HCT125", "U", "74HCT125", "Quad bus buffer with 3-state outputs, TTL-level inputs (3.3 V logic to 5 V)",
           "buffer level shifter HCT", hct125_left, hct125_right, half_w=7.62, pin_len=2.54,
           fp="Package_DIP:DIP-14_W7.62mm", datasheet="https://www.ti.com/lit/ds/symlink/sn74hct125.pdf"),
]

OUT.write_text("(kicad_symbol_lib (version 20251024) (generator \"kicad_symbol_editor\") (generator_version \"10.0\")\n"
               + "\n".join(symbols) + "\n)\n", encoding="utf-8")
print("wrote", OUT)
