#!/usr/bin/env bash
# Regenerate libraries, schematics, perfboard PCBs and wiring plans from 'Board Layouts.svg'.
#
#   scripts/generate.sh            # everything
#
# Overridable environment:
#   KICAD_MCP_DIR    checkout of the KiCad MCP server providing the kicad_mcp package
#                    (https://github.com/danielmader/KiCad_MCP, branch linux-support, until merged upstream)
#   KICAD_SYMBOL_DIR KiCad stock symbol libraries (auto-detected for the Flatpak)
#   KICAD_CLI        kicad-cli            (Flatpak: wrapper around 'flatpak run --command=kicad-cli org.kicad.KiCad')
#   KICAD_PYTHON     Python with pcbnew   (Flatpak: wrapper around 'flatpak run --command=python3 org.kicad.KiCad')
#   STOCK_FP_DIR     stock footprint libraries as seen by KICAD_PYTHON (Flatpak: /app/extensions/Library/footprints)
#   WORK             scratch directory; must be under $HOME for the Flatpak sandbox
#   SOURCE_DATE_EPOCH creation date written into the Inkscape PDFs (default 2026-11-30)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(dirname "$HERE")"                       # .../hardware/kicad
SVG="$(dirname "$PROJ")/drawings/Board Layouts.svg"
KICAD_MCP_DIR="${KICAD_MCP_DIR:-$HOME/Making/GH_KiCad_MCP}"
FLATPAK_LIBS=/var/lib/flatpak/runtime/org.kicad.KiCad.Library.Symbols/x86_64/stable/active/files/symbols
KICAD_SYMBOL_DIR="${KICAD_SYMBOL_DIR:-$( [ -d "$FLATPAK_LIBS" ] && echo "$FLATPAK_LIBS" || echo /usr/share/kicad/symbols )}"
KICAD_CLI="${KICAD_CLI:-kicad-cli}"
KICAD_PYTHON="${KICAD_PYTHON:-kicad-python}"
STOCK_FP_DIR="${STOCK_FP_DIR:-/app/extensions/Library/footprints}"
WORK="${WORK:-${XDG_CACHE_HOME:-$HOME/.cache}/ledclock-generate}"
# fixed PDF creation date, so a rerun with the same input gives the same PDF bytes
SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(date -u -d 2026-11-30 +%s)}"
mkdir -p "$WORK/tmp"

declare -A BOARD=([A]="Board_ESP-WROOM-32/LEDclock_Board_ESP-WROOM-32" [B]="Board_ESP32-S3/LEDclock_Board_ESP32-S3")

echo "== layout and libraries"
python3 -I "$HERE/parse_layout.py" "$SVG" "$WORK/layout.json"
python3 -I "$HERE/make_lib.py" "$PROJ/LEDclock.kicad_sym"
python3 -I "$HERE/make_fp.py" "$PROJ/LEDclock.pretty"

echo "== schematics"
build() {  # <schematic> <variant>
    ( cd "$KICAD_MCP_DIR" && env KICAD_SYMBOL_DIR="$KICAD_SYMBOL_DIR" TMPDIR="$WORK/tmp" \
        uv run --frozen python -I "$HERE/build_sch.py" "$1" "$2" )
    "$KICAD_CLI" sch erc --format json -o "$WORK/erc.json" "$1" >/dev/null 2>&1
    python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); n=sum(len(s['violations']) for s in d['sheets']); print('   ERC violations:', n)" "$WORK/erc.json"
}
build "$PROJ/LEDclock_DCF77-RTC-BAT.kicad_sch" all
for V in A B; do build "$PROJ/${BOARD[$V]}.kicad_sch" "$V"; done
# overview schematic as SVG for the README
"$KICAD_CLI" sch export svg -e -o "$PROJ" "$PROJ/LEDclock_DCF77-RTC-BAT.kicad_sch" >/dev/null 2>&1
# kicad-cli writes the export time into <title> and ignores SOURCE_DATE_EPOCH
sed -i -E 's|(<title>SVG Image created as [^<]*) date [0-9T:-]+ |\1|' "$PROJ/LEDclock_DCF77-RTC-BAT.svg"

echo "== perfboards"
for V in A B; do
    B="$PROJ/${BOARD[$V]}"
    "$KICAD_CLI" sch export netlist --format kicadxml -o "$WORK/$V.xml" "$B.kicad_sch" >/dev/null 2>&1
    python3 -I "$HERE/make_spec.py" "$WORK/layout.json" "$V" "$WORK/$V.xml" "$WORK/spec_$V.json"
    cp -f "$HERE/gen_pcb.py" "$WORK/gen_pcb.py"   # the Flatpak sandbox only sees $HOME
    "$KICAD_PYTHON" "$WORK/gen_pcb.py" "$WORK/spec_$V.json" "$B.kicad_pcb" "$PROJ/LEDclock.pretty" "$STOCK_FP_DIR"
    python3 -I "$HERE/project_settings.py" "$WORK/spec_$V.json" "$B.kicad_pro"
    python3 -I "$HERE/render_wiring.py" "$WORK/spec_$V.json" "$(dirname "$B")/Verdrahtungsplan.svg"
    if flatpak info org.inkscape.Inkscape >/dev/null 2>&1; then
        flatpak run --env=SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" org.inkscape.Inkscape --export-type=png --export-dpi=150 --export-background-opacity=1 \
            -o "$(dirname "$B")/Verdrahtungsplan.png" "$(dirname "$B")/Verdrahtungsplan.svg" >/dev/null 2>&1 || true
        # PDF in 1:1 scale: printed at 100 % the hole grid matches the real perfboard
        flatpak run --env=SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" org.inkscape.Inkscape --export-type=pdf --export-text-to-path \
            -o "$(dirname "$B")/Verdrahtungsplan.pdf" "$(dirname "$B")/Verdrahtungsplan.svg" >/dev/null 2>&1 || true
    fi
    "$KICAD_CLI" pcb drc --schematic-parity --format json -o "$WORK/drc_$V.json" "$B.kicad_pcb" >/dev/null 2>&1
    python3 -I -c "
import json,sys,collections
d=json.load(open(sys.argv[1]))
c=collections.Counter(v['severity'] for v in d['violations'])
print('   DRC errors:', c.get('error',0), ' warnings:', c.get('warning',0),
      ' unconnected:', len(d['unconnected_items']), ' schematic parity:', len(d.get('schematic_parity',[])))" "$WORK/drc_$V.json"
done
