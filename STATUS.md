# Status

## `testing` auf den Boards testen, vor dem Merge nach `main` (offen, 2026-12-08)

`testing` ändert die Host-Umgebung (uv statt `requirements.txt`) und die
README. Im Arbeitsbaum liegt zusätzlich, noch nicht committet: `src/main.py`
startet ohne fehlende Komponenten und deaktiviert deren Funktion (Liste in der
README unter „Code ausführen“). Neu ist auch das Notebook `board_test.ipynb`
mit seinem Kernel `ipykernel` in den Dev-Abhängigkeiten; `pyrightconfig.json`
setzt kein `stubPath` mehr (README, „Wie die Stub-Auflösung funktioniert“).

Auf dem Host geprüft (2026-12-08): basedpyright, ty und ruff fehlerfrei. Ein
Lauf mit nachgebildeten MicroPython-Modulen (ESP32, ESP32-S3, nichts
angeschlossen) bricht nicht mehr ab; vorher brach er mit
`Exception: RTC 'RV-8263' nicht gefunden auf Adresse 0x51` ab. Noch nicht
geprüft: echte Boards.

Nicht geändert: die Treiber werfen weiter eine Exception, wenn ihr Gerät
fehlt (z. B. `python sht31.py` direkt auf dem Board), und die Skripte in
`playground/` brauchen ihre Hardware. ESP8266 wird nicht unterstützt (README,
Abschnitt „MicroPython auf den ESP32 flashen“).

Die Schritte und ihre Prüfungen stehen in `board_test.ipynb`: Zelle für Zelle
ausführen (Benutzung: erste Zelle). Die letzte Zelle listet die Ergebnisse;
diese in den Chat kopieren.

### Nach dem Test

Ergebnisse melden (die Zusammenfassung des Notebooks). Dann committet Claude
die Änderungen auf `testing` und öffnet den Pull Request `testing` → `main`.
