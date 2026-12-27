# reMattable – Schach für das reMarkable Paper Pro Move

Schach lernen und gegen Stockfish spielen: 41 Lektionen, 33.773 Aufgaben mit Wiederholung, 12 Spielstufen, Spiel zu zweit, Schachuhr, Auswertung der eigenen Partien. Läuft ohne Internet.

Kostenlos und ohne Gewähr. Kein Produkt von reMarkable und nicht mit reMarkable verbunden.

**Stand: läuft auf dem Paper Pro Move mit Software 3.29.1.**

## Einmalig einrichten
**Der Entwicklermodus löscht das Tablet und schwächt seinen Schutz.** Vorher alles mit der Cloud abgleichen.

1. Software-Version prüfen: Settings → General → Software. Nötig ist 3.28 oder 3.29. Automatische Updates ausschalten, nach Schritt 2 noch einmal.
2. Entwicklermodus: auf die Version tippen → Advanced → Developer Mode.
3. Kabel an den Mac. Das Kennwort steht unter Settings → General → Help → About → Copyrights and licenses → GPLv3 Compliance.
4. `ssh root@10.11.99.1`, dort [Vellum](https://github.com/vellum-dev/vellum-cli) nach dessen Anleitung installieren (Tablet braucht WLAN), dann:
   ```
   vellum add appload tripletap
   echo | /home/root/xovi/rebuild_hashtable
   /home/root/xovi/start
   ```

## Werkzeuge am Mac
Nötig sind Python 3 und Node. Alles Weitere liegt in `.werkzeuge/`:
```
python3 -m venv .werkzeuge/venv
.werkzeuge/venv/bin/pip install PySide6_Essentials ziglang
```
Dazu [Stockfish 19](https://github.com/official-stockfish/Stockfish/releases) entpacken: `stockfish-linux-arm64-universal` nach `.werkzeuge/sf-linux/`, `stockfish-macos-universal` nach `.werkzeuge/sf-mac/` (dort entsteht jeweils der Ordner `stockfish/`).

## App aufspielen
```
werkzeuge/bauen.sh
werkzeuge/verbinden.sh       # fragt das Kennwort einmal ab, hält 4 Stunden
werkzeuge/aufspielen.sh
```
Danach in AppLoad „Reload“ und „reMattable“ antippen.

## Danach
| Anlass | Schritt |
| --- | --- |
| Tablet neu gestartet | Einschaltknopf dreimal kurz drücken (oder `ssh root@10.11.99.1 /home/root/xovi/start`) |
| vor einem Update | am Tablet `vellum check-os <Version>`: nur aktualisieren, wenn AppLoad sie unterstützt |
| nach einem Update | `.werkzeuge/tablet-schluessel` löschen, dann am Tablet `rebuild_hashtable` und `start` wie oben |
| zurück zum Original | neu starten |

## Spielstand sichern
- **Kabel**: `werkzeuge/sichern.sh` legt ihn nach `~/Documents/Schach-Sicherung`, `werkzeuge/zurueckspielen.sh <Ordner>` holt ihn zurück.
- **Cloud**: in der App unter „Spielstand“, als PDF im Ordner „reMattable“ in den Dokumenten. Nach der ersten von Hand alle 14 Tage von selbst.

## Entwickeln
```
.werkzeuge/venv/bin/python werkzeuge/vorschau.py      # App am Mac
python3 werkzeuge/alle_tests.py                       # rund 3 Minuten
node werkzeuge/pruefe_lektionen.js && node werkzeuge/pruefe_mit_engine.js
```
Aufbau und Regeln: [BAUENTWURF.md](BAUENTWURF.md). `.werkzeuge/` enthält geladene Programme und wird nicht eingecheckt.

## Lizenz
[GPL v3](LICENSE). Fremde Bestandteile mit eigenen Lizenzen: [LIZENZEN.txt](LIZENZEN.txt).
