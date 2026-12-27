#!/bin/bash
# Hält eine Verbindung zum Tablet 4 Stunden offen: Kennwort nur einmal nötig, auf dem Tablet bleibt nichts zurück.
# Beenden: werkzeuge/verbinden.sh aus
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${1:-}" != aus ] || exec ssh -o ControlPath="$HOME/.ssh/schach-tablet" -O exit tablet
OFFENHALTEN=1
source werkzeuge/geraet.sh
fern "sed -n 's/^IMG_VERSION=\"*\([0-9.]*\).*/Verbunden. Geräte-Software \1/p' /etc/os-release"
