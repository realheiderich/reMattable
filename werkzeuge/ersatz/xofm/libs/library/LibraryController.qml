pragma Singleton
import QtQml

// Platzhalter für die Vorschau am Mac: merkt sich nur, welche Ordner angelegt würden.
QtObject {
    property bool scheitert: false
    property var angelegt: []

    function createCollection(parent, name) {
        if (scheitert) return "";
        angelegt = angelegt.concat([parent + "/" + name]);
        return "neu-" + angelegt.length;
    }
}
