import QtQuick

// Wurzel der App: Zustand und Seitenstapel.
// Eine Seite ist eine Datei "Seite….qml" mit "property var app" und "property var daten"; es lebt immer nur die oberste.
Rectangle {
    id: app
    width: 954
    height: 1696
    color: "white"

    signal close
    function unloading() {}     // nie terminate(): bringt die Tablet-Oberfläche zum Absturz

    readonly property var zustand: speicher
    property var stapel: []     // {name, daten}

    function gehe(name, daten) {
        zeige(stapel.concat([{ name: name, daten: daten }]));
    }

    function ersetze(name, daten) {
        zeige(stapel.slice(0, -1).concat([{ name: name, daten: daten }]));
    }

    function zurueck() {
        if (stapel.length > 1) zeige(stapel.slice(0, -1));
    }

    // Wie das „x“ in der Leiste von AppLoad. Erst nach dem Tippen, denn AppLoad räumt die Oberfläche sofort ab.
    function schliesse() {
        Qt.callLater(close);
    }

    // Mit diesen Daten kommt die jetzige Seite wieder, wenn man zu ihr zurückkehrt.
    function merke(daten) {
        stapel[stapel.length - 1].daten = daten;
    }

    // Kurz nichts annehmen, wenn unter dem Finger etwas Neues liegt: das zweite Tippen eines Doppeltippens galt noch dem Alten.
    function sperre() {
        ruhe.restart();
    }

    function zeige(neu) {
        sperre();
        zustand.seiteWechselt();
        stapel = neu;
        const oben = neu[neu.length - 1];
        seite.setSource(oben.name + ".qml", { app: app, daten: oben.daten === undefined ? null : oben.daten });
    }

    Zustand {
        id: speicher
        onBereitChanged: app.gehe("SeiteStart")
        onLaeuftChanged: app.sperre()
    }

    Loader {
        id: seite
        anchors.fill: parent
    }

    // Fehlt eine Seite, führt der Pfeil zurück.
    Kopf {
        visible: seite.status === Loader.Error
        titel: "Seite fehlt"
        onZurueck: app.zurueck()
    }

    Timer { id: ruhe; objectName: "ruhe"; interval: 400 }
    MouseArea {
        anchors.fill: parent
        visible: ruhe.running
    }

    Warten {
        anchors.centerIn: parent
        visible: !speicher.bereit && !speicher.stumm
    }

    Rectangle {
        objectName: "meldung"
        visible: speicher.meldung !== ""
        y: 10
        width: parent.width
        height: 58
        color: "black"
        Text {
            anchors.centerIn: parent
            text: speicher.meldung
            color: "white"
            font.pixelSize: 28
        }
    }
}
