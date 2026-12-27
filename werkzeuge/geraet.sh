# Gemeinsames für die Skripte, die mit dem Tablet sprechen (per USB-Kabel, Entwicklermodus an).
ADRESSE="${TABLET:-10.11.99.1}"
HEIM="${HEIM:-/home/root}"
APPS=$HEIM/xovi/exthome/appload
DATEN=$HEIM/.local/share/schach

# Eigene Liste, weil das Tablet bei jedem Update einen neuen Schlüssel bekommt.
SCHLUESSEL="$PWD/.werkzeuge/tablet-schluessel"

# Eine Verbindung für alle Schritte, damit das Kennwort nur einmal nötig ist.
STEUER="$(mktemp -d)/ssh"
fern() { ssh -o ControlMaster=auto -o ControlPath="$STEUER" -o ControlPersist=60 -o ConnectTimeout=5 \
  -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$SCHLUESSEL" "root@$ADRESSE" "$@"; }
trap 'ssh -o ControlPath="$STEUER" -O exit "root@$ADRESSE" 2>/dev/null; rm -rf "$(dirname "$STEUER")"' EXIT

fern true || { echo "Tablet nicht erreichbar. Kabel angesteckt, Tablet entsperrt, Entwicklermodus an?
Nach einem Update des Tablets zuerst löschen: $SCHLUESSEL" >&2; exit 1; }
