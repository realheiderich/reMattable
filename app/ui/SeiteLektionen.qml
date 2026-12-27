import QtQuick

// Alle Lektionen, nach Stufen; acht je Blatt.
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand

    property var alle: []
    property int stufe: 1
    property int blatt: 0
    readonly property var liste: alle.filter(l => l.stufe === stufe)
    readonly property int blaetter: Math.max(1, Math.ceil(liste.length / 8))

    Component.onCompleted: {
        alle = zustand.lektionen();
        const naechste = zustand.naechsteLektion();
        if (daten) {
            stufe = daten.stufe;
            blatt = daten.blatt;
        } else if (naechste) {
            stufe = naechste.stufe;
            blatt = Math.floor(liste.indexOf(naechste) / 8);
        }
    }

    function waehle(neueStufe, neuesBlatt) {
        stufe = neueStufe;
        blatt = neuesBlatt;
        app.merke({ stufe: stufe, blatt: blatt });
    }

    Kopf {
        titel: "Lernen"
        angabe: seite.blaetter > 1 ? seite.blatt + 1 + "/" + seite.blaetter : ""
        onZurueck: seite.app.zurueck()
    }

    Row {
        x: 48
        y: 196
        spacing: 24
        Repeater {
            model: 4
            Knopf {
                required property int index
                objectName: "stufe-" + (index + 1)
                anteil: 4
                text: "Stufe " + (index + 1)
                gewaehlt: seite.stufe === index + 1
                onGetippt: seite.waehle(index + 1, 0)
            }
        }
    }

    Column {
        y: 320
        Repeater {
            model: seite.liste.slice(seite.blatt * 8, seite.blatt * 8 + 8)
            Zeile {
                required property var modelData
                objectName: "lektion-" + modelData.id
                text: modelData.titel
                haken: seite.zustand.lektion(modelData.id).fertig
                onGetippt: seite.app.gehe("SeiteLektion", { id: modelData.id })
            }
        }
    }

    Item {
        x: 48
        y: 1560
        visible: seite.blaetter > 1
        Knopf {
            objectName: "blatt-zurueck"
            visible: seite.blatt > 0
            anteil: 3
            pfeil: -1
            onGetippt: seite.waehle(seite.stufe, seite.blatt - 1)
        }
        Knopf {
            objectName: "blatt-vor"
            visible: seite.blatt < seite.blaetter - 1
            x: 588
            anteil: 3
            pfeil: 1
            onGetippt: seite.waehle(seite.stufe, seite.blatt + 1)
        }
    }
}
