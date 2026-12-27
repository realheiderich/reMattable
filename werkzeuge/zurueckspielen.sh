#!/bin/bash
# Spielt eine Sicherung zurück aufs Tablet. Der dortige Stand wird vorher zur Seite gelegt, nicht gelöscht.
# Aufruf: werkzeuge/zurueckspielen.sh <Ordner der Sicherung>
set -euo pipefail
QUELLE=$(cd "${1:?Ordner der Sicherung angeben}" && pwd)
cd "$(dirname "$0")/.."
[ -n "$(find "$QUELLE" -maxdepth 1 -name 'stand*' -print -quit)" ] || { echo "In $QUELLE liegt kein Spielstand." >&2; exit 1; }
source werkzeuge/geraet.sh
# Erst am Mac fertig packen: lässt sich dort etwas nicht lesen, bleibt das Tablet unberührt.
PAKET="$(dirname "$STEUER")/stand.tar"
COPYFILE_DISABLE=1 tar -C "$QUELLE" -cf "$PAKET" .
fern "set -e
  N=$DATEN.neu; rm -rf \$N; mkdir -p \$N; tar -C \$N -xof -
  pkill -f 'backend/[e]ntry /tmp/schach.sock' || true
  if [ -d $DATEN ]; then mv $DATEN $DATEN.vorher-\$(date +%Y%m%d%H%M%S); fi
  mv \$N $DATEN" < "$PAKET"
echo "Zurückgespielt. App auf dem Tablet neu öffnen."
