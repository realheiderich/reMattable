# Gemeinsames für die Skripte, die mit dem Tablet sprechen (per USB-Kabel, Entwicklermodus an).
ADRESSE="${TABLET:-10.11.99.1}"
HEIM="${HEIM:-/home/root}"
APPS=$HEIM/xovi/exthome/appload
DATEN=$HEIM/.local/share/schach
# Beendet das Hintergrundprogramm (das Tablet hat kein pkill). [e] verhindert, dass der Befehl sich selbst findet.
# Bricht ab, solange die App offen ist (dann läuft Stockfish): sonst stürzt die Tablet-Oberfläche ab.
STOPP='P=${PROC:-/proc}
  ist() { tr "\0" " " < $1/cmdline 2>/dev/null | grep -q "$2"; }
  for p in $P/[0-9]*; do
    if ist $p "backend/[s]tockfish"; then echo "Die App ist noch offen. Erst auf dem Tablet schließen." >&2; exit 1; fi
  done
  for p in $P/[0-9]*; do
    if ist $p "backend/[e]ntry /tmp/schach.sock"; then kill -USR1 ${p#$P/}; sleep 1; fi
  done'

# Eigene Liste, weil das Tablet bei jedem Update einen neuen Schlüssel bekommt.
SCHLUESSEL="$PWD/.werkzeuge/tablet-schluessel"

# Eine Verbindung für alle Schritte, damit das Kennwort nur einmal nötig ist.
# Hält werkzeuge/verbinden.sh schon eine offen, wird sie mitbenutzt und bleibt danach bestehen.
ABLAGE="$(mktemp -d)"
DAUER="$HOME/.ssh/schach-tablet"
STEUER="$ABLAGE/ssh"; HALTEN=60
if [ -n "${OFFENHALTEN:-}" ] || ssh -o ControlPath="$DAUER" -O check "root@$ADRESSE" 2>/dev/null; then
  STEUER="$DAUER"; HALTEN=4h
  mkdir -p -m 700 "$HOME/.ssh"
fi
fern() { ssh -o ControlMaster=auto -o ControlPath="$STEUER" -o ControlPersist=$HALTEN -o ConnectTimeout=5 \
  -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$SCHLUESSEL" "root@$ADRESSE" "$@"; }
trap '[ "$STEUER" = "$DAUER" ] || ssh -o ControlPath="$STEUER" -O exit "root@$ADRESSE" 2>/dev/null; rm -rf "$ABLAGE"' EXIT

fern true || { echo "Tablet nicht erreichbar. Kabel angesteckt, Tablet entsperrt, Entwicklermodus an?
Nach einem Update des Tablets zuerst löschen: $SCHLUESSEL" >&2; exit 1; }
