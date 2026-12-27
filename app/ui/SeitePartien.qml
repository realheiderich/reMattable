import QtQuick

// Beendete Partien, neueste zuerst; Tippen öffnet die Auswertung.
Item {
    id: seite
    property var app
    property var daten      // gemerktes Blatt
    readonly property var zustand: app.zustand

    readonly property int je: 8
    property var liste: null
    property int blatt: daten || 0
    readonly property int blaetter: liste ? Math.max(1, Math.ceil(liste.length / je)) : 1

    Component.onCompleted: zustand.ladePartien(l => liste = l)

    function blaettere(um) {
        blatt += um;
        app.merke(blatt);
    }

    Kopf {
        titel: "Partien"
        angabe: seite.blaetter > 1 ? seite.blatt + 1 + "/" + seite.blaetter : ""
        wartet: seite.liste === null
        onZurueck: seite.app.zurueck()
    }

    Text {
        objectName: "leer"
        visible: seite.liste !== null && seite.liste.length === 0
        x: 48
        y: 220
        text: "Noch keine Partie"
        color: "black"
        font.pixelSize: 36
    }

    Column {
        y: 196
        Repeater {
            model: seite.liste ? seite.liste.slice(seite.blatt * seite.je, (seite.blatt + 1) * seite.je) : []
            Zeile {
                id: zeile
                required property var modelData
                objectName: "partie-" + modelData.nr
                text: Qt.formatDate(new Date(modelData.nr * 1000), "dd.MM.yyyy")
                rechts: seite.zustand.ergebnisText(modelData) + " · " + Math.ceil(modelData.zuege.length / 2) + " Züge"
                onGetippt: seite.app.gehe("SeiteAuswertung", { partie: modelData })
                Text {
                    x: 330
                    height: parent.height
                    text: seite.zustand.gegnerText(zeile.modelData)
                    color: zeile.schrift
                    font.pixelSize: 36
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }

    Knopf {
        objectName: "neuere"
        visible: seite.blatt > 0
        x: 48
        y: 1560
        anteil: 3
        pfeil: -1
        onGetippt: seite.blaettere(-1)
    }
    Knopf {
        objectName: "aeltere"
        visible: seite.blatt < seite.blaetter - 1
        x: 636
        y: 1560
        anteil: 3
        pfeil: 1
        onGetippt: seite.blaettere(1)
    }
}
