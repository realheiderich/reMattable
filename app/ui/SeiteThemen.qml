import QtQuick
import "../daten/themen.js" as Themen

// Themenwahl: drei Gruppen, je zwei Spalten mit höchstens 13 Zeilen.
Item {
    id: seite
    property var app
    property var daten
    property int gruppe: daten ? daten.gruppe : 0

    Kopf { titel: "Thema"; onZurueck: seite.app.zurueck() }

    Row {
        x: 48
        y: 196
        spacing: 24
        Repeater {
            model: Themen.GRUPPEN
            Knopf {
                required property var modelData
                required property int index
                objectName: "gruppe-" + index
                anteil: 3
                text: modelData.titel
                gewaehlt: seite.gruppe === index
                onGetippt: {
                    seite.gruppe = index;
                    seite.app.merke({ gruppe: index });
                }
            }
        }
    }

    Grid {
        y: 320
        columns: 2
        Repeater {
            model: Object.keys(Themen.GRUPPEN[seite.gruppe].themen)
            Zeile {
                required property string modelData
                required property int index
                objectName: "thema-" + modelData
                width: 477
                height: 103
                randLinks: index % 2 ? 12 : 48
                randRechts: index % 2 ? 48 : 12
                text: Themen.THEMEN[modelData]
                onGetippt: seite.app.gehe("SeiteAufgabe", { modus: "thema", thema: modelData })
            }
        }
    }
}
