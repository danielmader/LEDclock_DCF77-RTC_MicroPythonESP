# LEDclock_DCF77-RTC_MicroPythonESP

MicroPython-LED-Uhr auf MAX7219-Punktmatrix-Modulen mit DCF77-Zeitzeichenempfänger,
batteriegepufferter externer RTC (RV-8263), Temperatur-/Luftfeuchtesensor (SHT31)
und Helligkeitssensor (TEMT6000) zur automatischen Display-Dimmung.

Es gibt zwei Hardware-Varianten mit identischer Software:

* **Board 1: ESP-WROOM-32** (NodeMCU)
* **Board 2: ESP32-S3-WROOM-1** (N16R8)


Boardvarianten & Pinbelegung
----------------------------

Die Pinbelegung liegt nicht mehr im Code, sondern in JSON-Dateien in `src/`:

* `board_esp-wroom-32.json` — Board 1
* `board_esp32-s3-wroom-1.json` — Board 2

Das Modul `src/boardconfig.py` erkennt das Board zur Laufzeit automatisch
(über `os.uname().machine`) und lädt die passende Datei. Es genügt also, beide
JSON-Dateien mit auf das Gerät zu kopieren. Für Sonderaufbauten kann eine Datei
`board.json` auf dem Gerät abgelegt werden, die dann Vorrang hat.

| Funktion / Peripherie | Signal      | ESP-WROOM-32 | ESP32-S3-WROOM-1 | Anmerkung |
| :-------------------- | :---------- | :----------- | :--------------- | :-------- |
| I2C (RV-8263, SHT31)  | SDA         | GPIO23       | GPIO8            | 50 kHz, interne Pull-ups |
|                       | SCL         | GPIO22       | GPIO9            | |
| TEMT6000              | ADC         | GPIO36 (ADC1_CH0) | GPIO4 (ADC1_CH3) | zwingend ADC1 (ADC2 kollidiert mit Wi-Fi) |
| DCF77                 | DATA        | GPIO13       | GPIO14           | Eingang mit Pull-up |
| MAX7219               | DIN (MOSI)  | GPIO19       | GPIO42           | S3: GPIO19/20 sind USB! |
|                       | SCLK        | GPIO5        | GPIO1            | |
|                       | CS          | GPIO18       | GPIO2            | |
| MAX7219 Power ON/OFF  | GPIO out    | –            | –                | kein Schalter; Anzeige aus per Shutdown-Register: `display.power(False)` |
| Status-LED            | GPIO out    | GPIO2        | –                | S3-DevKit hat nur RGB-LED (GPIO48) |

Wichtige Hinweise zum ESP32-S3 (Details in `doc/pinout.md`):

* **GPIO19/20** sind das native USB-Interface — nicht extern beschalten.
* **GPIO0** ist Strapping-Pin (Bootloader) — nicht als Power-Control verwenden.
* **N16R8 (8 MB Octal-PSRAM):** GPIO33–37 sind intern belegt; die herausgeführten
  GPIO35–37 dürfen **nicht** beschaltet werden.
* **MAX7219 an 5 V:** MOSI, CS und SCLK laufen über einen Pegelwandler 74HCT125 (U4, mit
  100 nF an C2) und kommen mit 5-V-Pegel am MAX7219 an. Der 74HCT125 erkennt ab 2 V ein HIGH
  (TI-Datenblatt SCLS069G). Die Pins in der Firmware bleiben gleich. Variante A (ESP-WROOM-32)
  hat keinen Pegelwandler.


Batterie-Backup für RV-8263 RTC
-------------------------------

Anschlüsse am Beispiel ESP-WROOM-32 (beim ESP32-S3: SDA = GPIO8, SCL = GPIO9):

    ESP-WROOM-32 NodeMCU

    VCC (3.3V ESP) -----------------+-------+-------+
                                    |       |       |
                                    [R1]    [R2]    [D1] (Schottky)
                                    10k     10k     |
                                    |       |       |
    SDA (GPIO 23) ------------------+----------------------- SDA (RV-8263)
                                            |       |
    SCL (GPIO 22) --------------------------+--------------- SCL (RV-8263)
                                                    |
                                                    +------- VCC (RV-8263)
                                                    |
    Batterie (+) ----------[D2] (Schottky) ---------+
    (Knopfzelle)

    GND (ESP) --------------------------------------+------- VSS (RV-8263)
                                                    |
    Batterie (-) -----------------------------------+


* R1 = R2: 10 kOhm
* D1 = D2: Schottky-Diode BAT 42/43 oder BAT 86


Schaltbild Peripherie (ohne Backup-Batterie)
--------------------------------------------

Anschlusspläne für beide Boards liegen in `hardware/drawings/` (Aufbau des Ordners: [hardware/README.md](./hardware/README.md)):

* [Wiring Diagram ESP-WROOM-32](./hardware/drawings/Wiring%20Diagram_ESP-WROOM-32.png) ([PDF](./hardware/drawings/Wiring%20Diagram_ESP-WROOM-32.pdf))
* [Wiring Diagram ESP32-S3-WROOM-1](./hardware/drawings/Wiring%20Diagram_ESP32-S3-WROOM-1.png) ([PDF](./hardware/drawings/Wiring%20Diagram_ESP32-S3-WROOM-1.pdf))

ASCII-Übersicht am Beispiel ESP-WROOM-32:

    ESP-WROOM-32 NodeMCU

    3V3  -----------------------------------+------------------+------------------+
                                            |                  |                  |
                                            |                  |                  +---- VCC (MAX7219)
                                            |                  +----------------------- VCC (TEMT6000)
                                            +------------------------------------------ VCC (I2C: RV-8263, SHT31)

    5V (VIN) --------------------------------------------------- VCC (DCF77)

    GND  -----------------------------------+------------------+------------------+------------------+
                                            |                  |                  |                  |
                                            |                  |                  |                  +---- GND (MAX7219)
                                            |                  |                  +---- GND (DCF77)
                                            |                  +----------------------- GND (TEMT6000)
                                            +------------------------------------------ VSS (I2C: RV-8263, SHT31)

    GPIO23 (SDA) ---------------------------+------------------ SDA (RV-8263)
                                            |
                                            +------------------ SDA (SHT31)

    GPIO22 (SCL) ---------------------------+------------------ SCL (RV-8263)
                                            |
                                            +------------------ SCL (SHT31)

    GPIO36 (ADC) ------------------------------------------------ AO/OUT (TEMT6000)

    GPIO13 -------------------------------------------------------- DATA/OUT (DCF77)

    GPIO19 (SPI MOSI) ------------------------------------------------ DIN (MAX7219)

    GPIO18 (SPI CS) -------------------------------------------------- CS (MAX7219)

    GPIO5  (SPI SCLK) ------------------------------------------------ SCLK (MAX7219)


Hinweis DCF77 Versorgung
------------------------

- Der DCF77-Empfänger kann mit 5V versorgt werden; das ist für die Signalqualität
  oft etwas robuster.
- Wichtig: Das DCF77-Datensignal muss dann auf 3.3V-Pegel zum ESP32 angepasst
  werden (Spannungsteiler, Pegelwandler oder Open-Collector mit 3.3V Pull-up).
- Läuft das Modul sauber mit 3.3V, ist das meist die einfachste und sicherste
  Lösung, weil kein Pegelwandler nötig ist.
- DCF77-Empfänger reagieren empfindlich auf Wi-Fi-Störungen und sollten räumlich
  getrennt vom ESP32 platziert werden.


Software
--------

Die Skripte liegen in `src/`:

* `main.py` — Hauptprogramm (asyncio-Tasks: DCF77-Empfang, Zeit-Sync, Sensorik, Anzeige)
* `boardconfig.py` — lädt die Pinbelegung aus `board_*.json` (Auto-Erkennung)
* `dcf77.py` — DCF77-Dekoder
* `rv8263.py` — Treiber externe RTC RV-8263
* `sht31.py` — Treiber Temperatur-/Feuchtesensor SHT31
* `temt6000.py` — Treiber Helligkeitssensor TEMT6000
* `max7219wrapper.py`, `characters.py` — Display-Ansteuerung und Fonts
* `lib/max7219.py` — MAX7219-Basistreiber (mcauser), auf dem Gerät nach `/lib`
* `playground/` — Diagnose-Skripte (DCF77-Analyzer, I2C-Diagnose)


Installation (Host)
-------------------

Das Repository ist ein [uv](https://docs.astral.sh/uv/)-Projekt. Auf dem Host
wird nur `uv` gebraucht; Python 3.11 holt uv bei Bedarf selbst
(`.python-version`).

    uv sync                       ## legt .venv aus pyproject.toml + uv.lock an
    ./scripts/update-typeshed.sh  ## baut .typeshed/ für ty aus den Stubs

`uv sync` installiert die gesperrten Versionen der Entwicklungswerkzeuge:

* `micropython-esp32-stubs` — Typ-Stubs für `machine`, `network`, `time.ticks_ms()`
  usw. (zieht `micropython-stdlib-stubs` automatisch mit)
* `basedpyright` — Typechecker, gleiche Engine wie Pylance
* `ty` — Typechecker von Astral (Hersteller von ruff/uv)
* `ruff` — Linter (Import-Sortierung, Code-Stil, Komplexität)
* `mpremote` — kopiert Dateien aufs Board, führt Code aus, öffnet die REPL
* `esptool` — schreibt die MicroPython-Firmware auf den ESP32

Jedes Werkzeug läuft mit `uv run <werkzeug>`; eine venv muss nicht aktiviert
werden. Werkzeuge aktualisieren: `uv sync --upgrade`, danach
`./scripts/update-typeshed.sh` erneut ausführen.


MicroPython auf den ESP32 flashen (einmalig)
--------------------------------------------

Firmware-`.bin` herunterladen, Flash löschen, Firmware schreiben. Der Offset
hängt vom Chip ab:

| Board | Firmware | Offset |
|-------|----------|--------|
| ESP-WROOM-32 | [ESP32_GENERIC](https://micropython.org/download/ESP32_GENERIC/) | `0x1000` |
| ESP32-S3-WROOM-1 | [ESP32_GENERIC_S3](https://micropython.org/download/ESP32_GENERIC_S3/) | `0` |

    uv run mpremote devs          ## zeigt den seriellen Port, z.B. /dev/ttyUSB0 oder /dev/ttyACM0
    uv run esptool --port /dev/ttyUSB0 erase-flash
    uv run esptool --port /dev/ttyUSB0 --baud 460800 write-flash 0x1000 ESP32_GENERIC-<datum>-<version>.bin

Verbindet sich esptool nicht, das Board in den Download-Modus bringen: BOOT
halten, RESET drücken und loslassen, BOOT loslassen.

Ein ESP8266 wird nicht unterstützt: Die Firmware ESP8266_GENERIC hat keine
f-Strings (`MICROPY_PY_FSTRINGS (0)` in ihrer `mpconfigboard.h`), der Code
bricht dort schon beim Import mit einem `SyntaxError` ab.


Code aufs Board schreiben
-------------------------

Alle `.py` aus `src/` sowie **beide** `board_*.json` kommen ins
Wurzelverzeichnis des Geräts, `src/lib/max7219.py` nach `/lib/max7219.py`.
`main.py` startet nach jedem Reset.

    uv run mpremote connect /dev/ttyUSB0 cp src/*.py src/board_*.json : + cp -r src/lib/ : + reset

Ohne `connect` nimmt mpremote den ersten seriellen Port, den es findet.
Abkürzungen: `u0` steht für `connect /dev/ttyUSB0`, `a0` für
`connect /dev/ttyACM0`.

Weitere nützliche Befehle:

    uv run mpremote ls                        ## Dateien auf dem Board anzeigen
    uv run mpremote rm :main_clocktask.py     ## Datei löschen
    uv run mpremote cp :main.py main.py       ## Datei zurück auf den Host kopieren


Code ausführen
--------------

mpremote stoppt ein laufendes Programm mit Ctrl-C, bevor es einen Befehl
ausführt.

    uv run mpremote reset                            ## Hard-Reset: startet main.py
    uv run mpremote run src/playground/diag_i2c.py   ## Skript vom Host ausführen, ohne es zu kopieren
    uv run mpremote repl                             ## interaktive REPL, Ende mit Ctrl-] oder Ctrl-x

Fehlt eine Komponente, startet die Uhr ohne sie und meldet sie mit einer
Zeile `[BOOT] … nicht verfügbar (…) - Funktion deaktiviert`:

* ohne RV-8263: Zeit nur in der internen RTC; DCF77 stellt direkt die interne RTC
* ohne SHT31: `----` statt Temperatur und Feuchte
* ohne TEMT6000-Pin: feste Helligkeit. Ein nicht angeschlossener TEMT6000
  fällt nicht auf: der Code liest den offenen ADC-Eingang wie einen Messwert.
* ohne DCF77-Pin: keine Zeit-Synchronisation. Ein nicht angeschlossener
  Empfänger liefert nur keine Minute.
* ohne Display-Pins: Uhrzeit nur auf der Konsole (`[DISPLAY] …`). Ein nicht
  angeschlossenes Display fällt nicht auf, SPI sendet nur.

`run` schickt nur das Skript; die Module, die es importiert, müssen schon auf
dem Board liegen. Zum Testen ohne Kopieren `src/` auf dem Board einhängen.
mpremote hängt es unter `/remote` ein, macht es zum aktuellen Verzeichnis und
öffnet die REPL. Dort das Programm importieren, mit Ctrl-C stoppen:

    uv run mpremote mount src
    >>> import main

`board_test.ipynb` geht diese Schritte auf echten Boards Zelle für Zelle durch
und prüft die Ausgaben (Benutzung: erste Zelle).

### Alternative: pyboard.py

[pyboard.py](https://docs.micropython.org/en/latest/reference/pyboard.py.html)
ist ein einzelnes Skript aus dem MicroPython-Repository, kein PyPI-Paket.
`tools/pyboard.py` von
[github.com/micropython/micropython](https://github.com/micropython/micropython/blob/master/tools/pyboard.py)
herunterladen. Es braucht nur pyserial, das `uv sync` schon installiert:

    uv run python pyboard.py --device /dev/ttyUSB0 -f cp src/dcf77.py :      ## Datei kopieren
    uv run python pyboard.py --device /dev/ttyUSB0 src/playground/diag_i2c.py   ## Skript vom Host ausführen


Entwicklung: Linting & Typechecking
-----------------------------------

### Checker ausführen

    uv run basedpyright src       ## Konfiguration: pyrightconfig.json
    uv run ty check               ## Konfiguration: pyproject.toml [tool.ty]
    uv run ruff check src         ## Linter, Konfiguration: pyproject.toml [tool.ruff]

Alle drei müssen fehlerfrei durchlaufen (Stand der letzten Bereinigung:
0 Fehler / "All checks passed").

*(Hinweis: Das npm-Paket `pyright` selbst braucht eine Node-Runtime mit
`libatomic.so.1` — `basedpyright` bringt dagegen alles als Python-Wheel mit
und liest dieselbe `pyrightconfig.json`.)*

### Wie die Stub-Auflösung funktioniert (wichtig bei Problemen)

Die MicroPython-Stubs liegen nach der Installation **flach** in den
site-packages (`time.pyi`, `machine.pyi`, ...), zusätzlich liefert
`micropython-stdlib-stubs` ein partielles `stdlib/`-Verzeichnis (u.a. `asyncio`
mit `sleep_ms`). Die beiden Checker finden sie unterschiedlich:

* **basedpyright/Pylance:** `typeshedPath` in `pyrightconfig.json` zeigt auf
  `.venv/lib/python3.11/site-packages` (dessen `stdlib/`); die flachen Stubs
  kommen aus der venv. Bei einem Wechsel der Python-Version muss der Pfad
  angepasst werden! `stubPath` nicht auf site-packages setzen: dann verdecken
  echte Module dort, z. B. `typing_extensions.py`, die stdlib-Stubs.
* **ty:** kennt keinen `stubPath`, sondern nur ein komplettes Ersatz-Typeshed
  (`[tool.ty.environment].typeshed = ".typeshed"` in `pyproject.toml`).
  `scripts/update-typeshed.sh` baut dieses Verzeichnis aus den installierten
  Stubs zusammen (stdlib-Stubs + das dort fehlende `time.pyi`).
  **Nach jedem Update der Stubs erneut ausführen:**

      uv sync --upgrade-package micropython-esp32-stubs
      ./scripts/update-typeshed.sh

### Bekannte Stolperfallen (ty 0.0.65)

* Das generierte Typeshed darf **nicht** `typings/` heißen (implizites
  Stub-Verzeichnis von ty → Absturz "dependency graph cycle"). Deshalb `.typeshed/`.
* `src` nicht zusätzlich in `[tool.ty.environment].extra-paths` eintragen —
  es ist bereits First-Party-Root, die Doppelung führt ebenfalls zum Absturz.
* ty versteht mypy-Fehlercodes nicht: `# type: ignore[operator]` unterdrückt
  nur Pylance/basedpyright. Für ty muss zusätzlich `# ty: ignore[<regel>]` an
  die Zeile (Beispiele in `main.py` bei der Driftkompensation).
* Ticks sind in den Stubs bewusst opak typisiert (`_TicksMs`): direkte
  Arithmetik wie `ticks_ms() % 1000` wird angemeckert — gewollt ist
  `time.ticks_diff()` / `time.ticks_add()`.

### VSCode

Empfohlene Extensions: **Pylance** (oder basedpyright) und **ty**. Damit die
Extensions die Checker aus der venv verwenden, stehen in der Workspace-Datei
(`*.code-workspace` ist gitignored, ggf. neu anlegen):

    "settings": {
        "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
        "ty.importStrategy": "fromEnvironment",
        "basedpyright.importStrategy": "fromEnvironment"
    }


ASCII-Boardplan DIN-Lochraster 32x54 (einseitig, ESP-WROOM-32)
--------------------------------------------------------------

Schienen horizontal, Signale vertikal mit Drahtbruecken.

        +----------------------------------------------------+
    01  |5V==================================================|
        |....................................................|
        |3V3=================================================|
        |....................................................|
    05  |GND=================================================|
        |....................................................|
        |SDA=================================================|
        |SCL=================================================|
        |....................................................|
    10  |...................ESP32 NodeMCU....................|
        |   L01 3V3    o......................o GND    R01   |
        |   L02 RESET  o......................o GPIO23 R02   |
        |   L03 GPIO36 o......................o GPIO22 R03   |
        |   L04 GPIO39 o......................o INT    R04   |
    15  |   L05 GPIO34 o......................o INT    R05   |
        |   L06 GPIO35 o......................o GPIO21 R06   |
        |   L07 GPIO32 o......................o GND    R07   |
        |   L08 GPIO33 o......................o GPIO19 R08   |
        |   L09 GPIO25 o......................o GPIO18 R09   |
    20  |   L10 GPIO26 o......................o GPIO5  R10   |
        |   L11 GPIO27 o......................o GPIO17 R11   |
        |   L12 GPIO14 o......................o GPIO16 R12   |
        |   L13 GPIO12 o......................o GPIO4  R13   |
        |   L14 GND    o......................o GPIO0  R14   |
    25  |   L15 GPIO13 o......................o GPIO2  R15   |
        |   L16 INT    o......................o GPIO15 R16   |
        |   L17 INT    o......................o INT    R17   |
        |   L18 INT    o......................o INT    R18   |
        |   L19 5V     o......................o INT    R19   |
    30  |....................................................|
        |....................................................|
        |....................................................|
        +----------------------------------------------------+

Pinouts
-------

### RV-8263
* NC
* Vss
* NC (CLKOE)
* NC (INT)
* VDD
* NC (CLKOUT)
* SCL
* SDA

### SHT31
* VING
* GND
* SCL
* SDA

### TEMT6000
* OUT
* GND
* VCC

### DCF77
* VIN
* SIG
* GND

### MAX7219
* VCC
* GND
* DIN
* CS
* CLK

Lochrasterplatinenlayout
------------------------

Schaltplan und Lötpläne erzeugt `hardware/kicad/scripts/generate.sh` aus `hardware/drawings/Board Layouts.svg`.
Die Lötpläne gibt es auch als PDF im Maßstab 1:1.

![Schaltplan](./hardware/kicad/LEDclock_DCF77-RTC-BAT.svg)

![Verdrahtungsplan ESP-WROOM-32](./hardware/kicad/Board_ESP-WROOM-32/Verdrahtungsplan.png)
([PDF](./hardware/kicad/Board_ESP-WROOM-32/Verdrahtungsplan.pdf))

![Verdrahtungsplan ESP32-S3-WROOM-1](./hardware/kicad/Board_ESP32-S3/Verdrahtungsplan.png)
([PDF](./hardware/kicad/Board_ESP32-S3/Verdrahtungsplan.pdf))

![Grundriss](./hardware/photos/PXL_20260505_182216006.jpg)

![Bestückung](./hardware/photos/PXL_20260510_183133264.jpg)

![Bestückung](./hardware/photos/PXL_20260510_183204663.jpg)
