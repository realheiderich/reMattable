#!/bin/bash
# Baut das fertige App-Paket nach ausgabe/schach (für AppLoad auf dem Paper Pro Move).
set -euo pipefail
cd "$(dirname "$0")/.."
VENV=.werkzeuge/venv/bin
ZIEL=ausgabe/schach
rm -rf "$ZIEL"
mkdir -p "$ZIEL/backend"

"$VENV/python" -m ziglang cc -target aarch64-linux-musl -mcpu=cortex_a55 -static -std=c11 -O2 -s -Wall -Wextra -o "$ZIEL/backend/entry" backend/entry.c
"$VENV/pyside6-rcc" --binary --no-compress -o "$ZIEL/resources.rcc" app/application.qrc
cp app/manifest.json app/icon.png LIZENZEN.txt "$ZIEL/"
cp .werkzeuge/sf-linux/stockfish/stockfish-linux-arm64-universal "$ZIEL/backend/stockfish"
cp .werkzeuge/sf-linux/stockfish/Copying.txt "$ZIEL/backend/stockfish-LIZENZ.txt"
chmod 755 "$ZIEL/backend/entry" "$ZIEL/backend/stockfish"
xattr -cr "$ZIEL"

file "$ZIEL/backend/entry" | grep -q 'ARM aarch64.*statically linked' || { echo "entry ist kein statisches ARM-Programm" >&2; exit 1; }
du -sh "$ZIEL"
