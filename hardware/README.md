# Hardware

| Ordner | Inhalt | Gepflegt |
|---|---|---|
| `kicad/` | KiCad-Projekt: Übersichtsschaltplan, je Variante Schaltplan, Lochraster-Platine und Verdrahtungsplan zum Löten (`Board_*/Verdrahtungsplan.pdf`, 1:1) | erzeugt von `kicad/scripts/generate.sh`, siehe [kicad/scripts/README.md](kicad/scripts/README.md) |
| `drawings/` | `Board Layouts.svg`: Inkscape-Zeichnung der Lochraster-Platinen, **Eingabe für den Generator**. `Wiring Diagrams.svg`: Anschlusspläne der Devboards, mit PNG/PDF-Exporten | von Hand (Inkscape) |
| `photos/` | Fotos vom Aufbau | – |
| `archive/` | Alter Stand, nicht mehr pflegen: EasyEDA-Projekte (`*.epro`, `*.epro2`) mit Schaltplan-Export vom 2026-08-01 und die Exporte der Platinen-Entwürfe (`Board Layout_*`) **vor** den S3-Korrekturen (siehe [kicad/scripts/README.md](kicad/scripts/README.md)) | – |

Zum Löten gilt `kicad/Board_*/Verdrahtungsplan.pdf`, nicht `archive/Board Layout_*`.

Die Pinbelegung der Firmware steht in `src/board_*.json`, die Begründung der Pinwahl in
[doc/pinout.md](../doc/pinout.md).
