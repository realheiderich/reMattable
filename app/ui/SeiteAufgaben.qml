import QtQuick
import "../logik/lernen.js" as Lernen
import "../daten/themen.js" as Themen

// Übersicht der Aufgaben; beim ersten Mal die Anfangswertung.
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand

    readonly property var wertung: zustand.stand.wertung
    readonly property string schwaeche: Lernen.schwaechen(zustand.stand.themen).filter(t => Themen.THEMEN[t])[0] || ""
    property int faellig: 0

    Component.onCompleted: faellig = zustand.faelligeKarten().length

    Kopf { titel: "Aufgaben"; onZurueck: seite.app.zurueck() }

    Column {
        y: 196
        visible: seite.wertung === null
        Repeater {
            model: [{ wert: 600, text: "Neu" }, { wert: 800, text: "Kann die Regeln" }, { wert: 1400, text: "Vereinsspieler" }]
            Zeile {
                required property var modelData
                objectName: "anfang-" + modelData.wert
                text: modelData.text
                onGetippt: {
                    seite.app.sperre();
                    seite.zustand.setzeAnfangswertung(modelData.wert);
                }
            }
        }
    }

    Text {
        visible: seite.wertung !== null
        y: 212
        width: 954
        text: "Wertung"
        color: "black"
        font.pixelSize: 28
        horizontalAlignment: Text.AlignHCenter
    }
    Text {
        objectName: "wertung"
        visible: seite.wertung !== null
        x: 48
        y: 240
        width: 858
        height: 260
        text: seite.wertung ? seite.wertung.wert : ""
        color: "black"
        font.pixelSize: 160
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }

    Column {
        y: 540
        visible: seite.wertung !== null
        Zeile {
            objectName: "ueben"
            text: "Üben"
            onGetippt: seite.app.gehe("SeiteAufgabe", { modus: "ueben" })
        }
        Zeile {
            objectName: "wiederholen"
            text: "Wiederholen"
            rechts: seite.faellig
            onGetippt: if (seite.faellig) seite.app.gehe("SeiteAufgabe", { modus: "wiederholen" })
        }
        Zeile {
            objectName: "schwaechen"
            visible: seite.schwaeche !== ""
            text: "Schwächen"
            rechts: Themen.THEMEN[seite.schwaeche] || ""
            onGetippt: seite.app.gehe("SeiteAufgabe", { modus: "thema", thema: seite.schwaeche })
        }
        Zeile {
            objectName: "themen"
            text: "Thema wählen"
            onGetippt: seite.app.gehe("SeiteThemen")
        }
    }
}
