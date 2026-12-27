#!/bin/bash
# Holt den Spielstand vom Tablet nach ~/Documents/Schach-Sicherung/<Datum> (oder in den angegebenen Ordner).
set -euo pipefail
ZIEL="${1:-$HOME/Documents/Schach-Sicherung}/$(date +%Y-%m-%d_%H%M%S)"
case "$ZIEL" in /*) ;; *) ZIEL="$PWD/$ZIEL" ;; esac
cd "$(dirname "$0")/.."
source werkzeuge/geraet.sh
fern "[ -d $DATEN ]" || { echo "Auf dem Tablet gibt es noch keinen Spielstand." >&2; exit 1; }
# Bricht es ab, bleibt der Ordner als unvollständig erkennbar.
mkdir -p "$ZIEL-unvollstaendig"
fern "tar -C $DATEN -cf - ." | tar -C "$ZIEL-unvollstaendig" -xf -
mv "$ZIEL-unvollstaendig" "$ZIEL"
echo "Gesichert: $ZIEL ($(find "$ZIEL" -type f | wc -l | tr -d ' ') Dateien)"
