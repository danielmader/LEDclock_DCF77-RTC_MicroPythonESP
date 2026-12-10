# Generator für Schaltpläne und Lochrasterplatinen

Diese Skripte erzeugen das KiCad-Projekt aus zwei Quellen:

- **`../../drawings/Board Layouts.svg`**: die Inkscape-Zeichnungen der beiden Lochrasterplatinen
  (Bauteilpositionen und Drähte auf dem 2,54-mm-Raster)
- **den Netzen des EasyEDA-Schaltplans**, fest in `build_sch.py` und `boards.py` hinterlegt

```sh
scripts/generate.sh
```

Das Skript erzeugt bzw. überschreibt:

| Datei | Inhalt |
|---|---|
| `LEDclock.kicad_sym`, `LEDclock.pretty/` | Projektsymbole und -Footprints (Devboard-Sockel, RTC-Modul, 74HCT125, CR2032-Halter, C 7,62 mm und 5,08 mm) |
| `LEDclock_DCF77-RTC-BAT.kicad_sch` | Übersichtsschaltplan mit beiden Varianten |
| `LEDclock_DCF77-RTC-BAT.svg` | Übersichtsschaltplan als Bild (für das README) |
| `Board_ESP-WROOM-32/…` | Schaltplan und Platine Variante A (NodeMCU-32S) |
| `Board_ESP32-S3/…` | Schaltplan und Platine Variante B (ESP32-S3-DevKitC-1) |
| `Board_*/Verdrahtungsplan.svg/.png/.pdf` | farbiger Verdrahtungsplan zum Löten; das PDF ist 1:1 (bei 100 % gedruckt passt das Lochraster) |

Der Generator ist reproduzierbar: Zwei Läufe mit derselben Eingabe schreiben dieselben Dateien
(feste UUIDs, festes PDF-Datum). Eine Änderung im Diff ist also eine echte Änderung.

**Achtung:** Von Hand in KiCad gemachte Änderungen an diesen Dateien gehen beim nächsten Lauf
verloren. Entweder die Änderung hier im Generator (oder in der SVG) nachziehen, oder die
Dateien ab dann nur noch in KiCad pflegen.

## Voraussetzungen

- KiCad 10 mit `kicad-cli` und einem Python mit `pcbnew`. Beim Flatpak sind das kleine Wrapper
  in `~/.local/bin`:
  ```sh
  # kicad-cli
  exec flatpak run --command=kicad-cli org.kicad.KiCad "$@"
  # kicad-python
  exec flatpak run --command=python3 org.kicad.KiCad "$@"
  ```
- `uv` und ein Checkout des KiCad-MCP-Servers mit dem Paket `kicad_mcp`, das
  `build_sch.py` zum Schreiben der Schaltpläne nutzt: der Fork
  <https://github.com/danielmader/KiCad_MCP>, Tag `v0.9.5-fork.1` oder Branch `linux-support`.
  Das Original (skfine24/KiCad_MCP) hat die Linux-Korrekturen nicht übernommen
  ([PR #1](https://github.com/skfine24/KiCad_MCP/pull/1) ohne Merge geschlossen), deshalb pflegen
  wir den Fork. Pfad über `KICAD_MCP_DIR`, Standard `~/Making/GH_KiCad_MCP`.
- Optional Inkscape (Flatpak `org.inkscape.Inkscape`) für die PNG- und PDF-Version des Verdrahtungsplans.

Weitere Variablen (`KICAD_SYMBOL_DIR`, `STOCK_FP_DIR`, `WORK`) stehen oben in `generate.sh`.

## Ablauf

1. `parse_layout.py`: liest Drähte, Pins, Modulumrisse und Beschriftungen aus der SVG
   (inkl. Transformationen) in Rasterkoordinaten.
2. `make_lib.py`, `make_fp.py`: Projektsymbole und -Footprints.
3. `build_sch.py <sch> all|A|B`: Schaltpläne über `kicad_mcp.sch_edit`, danach ERC.
4. `boards.py`: Pad-Positionen und Netze je Platine, plus Prüfung „Layout gegen Schaltplan“
   (`python3 boards.py layout.json` zeigt Kurzschlüsse und Unterbrechungen der Original-Layouts).
5. `make_spec.py`: verknüpft Layout und Netzliste; bricht ab, wenn ein Pad im Layout ein anderes
   Netz hat als im Schaltplan.
6. `gen_pcb.py` (läuft mit `pcbnew`): baut die Platine.
7. `project_settings.py`: DRC-Regeln für Lochraster und Netzfarben in `.kicad_pro`/`.kicad_prl`.
8. `render_wiring.py`: farbiger Verdrahtungsplan. Danach DRC mit Schaltplan-Parität.

## Wie die Lochrasterplatine in KiCad abgebildet ist

| Auf der Platine | In KiCad |
|---|---|
| isolierter Draht oben | Leiterbahn F.Cu (0,5 mm) |
| Loch, in dem ein Drahtende verlötet ist | Via |
| Lötbrücke auf der Unterseite | Leiterbahn B.Cu (1,0 mm) |
| Brücke unten direkt von Pin zu Pin (C2 und die GND/OE-Pins von U4) | `BRIDGES` in `boards.py`, nicht in der SVG |
| intern verbundene GND/3V3-Pins eines Devboards | Jumper-Pad-Gruppe im Footprint |

Die Farben der Drähte stammen aus der SVG (häufigste Farbe pro Netz). Wo die Zeichnung eine Farbe
für mehrere Netze nutzt (Orange für +3V3, RTC_VDD und VBAT), bekommt das kleinere Netz eine
Ausweichfarbe. Im PCB-Editor zeigen sich die Netzfarben über **Darstellung → Netze**
(Netzfarben „Alle“ ist voreingestellt).

DRC-Einstellungen für Lochraster: kreuzende Drähte werden ignoriert, Courtyard-Überlappungen
(Bauteile unter gesteckten Modulen, eng stehende Widerstände) und das gemeinsame Loch der
Kathoden von D1/D2 sind Warnungen.

## Korrekturen am ESP32-S3-Layout

Die Prüfung in Schritt 4 hat im Entwurf für die S3-Platine diese Fehler gefunden. Bis 2026-12-02
hat ein eigenes Skript (`s3_fixes.py`) sie beim Generieren behoben; seitdem stehen die korrigierten
Drähte direkt in `Board Layouts.svg` (Mad, 2026-12-02: die SVG zeigt, was gelötet wird).

1. SHT31-VCC hing am RTC_VDD-Draht hinter den Dioden. Jetzt kommt er von +3V3 an der Anode von D2.
2. Der GND-Draht für MAX7219/RTC begann neben GPIO38 (Pin 35) statt an GND. Er läuft jetzt von der
   RTC-Masse über die MAX7219-Masse zur SHT31-Masse.
3. Der CS-Draht lief über das Anoden-Lötauge von D1. Er ist leicht verlegt.
4. MAX7219-VCC und C1 hängen direkt an +5V (Entscheidung: kein LM317-Schalter auf dieser
   Platine, GPIO21 bleibt frei). Neuer Draht von 5V0 des Devboards zum MAX7219.
