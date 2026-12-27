pragma Singleton
import QtQml

// Platzhalter für die Vorschau am Mac: meldet den Import, ohne etwas zu tun..
QtObject {
    property bool scheitert: false
    property string zuletzt: ""
    property string ordner: ""
    signal imported(var document, string parent, url url)
    signal failed(url url)

    function importFromUrls(urls, parent) {
        zuletzt = String(urls[0]);
        ordner = parent;
        Qt.callLater(() => scheitert ? failed(urls[0]) : imported(null, parent, urls[0]));
    }
}
