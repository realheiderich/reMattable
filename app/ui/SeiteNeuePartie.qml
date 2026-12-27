import QtQuick
import "../logik/staerke.js" as Staerke
import "../logik/uhr.js" as Uhr

Item {
    id: seite
    property var app
    property var daten      // Stufe der eben beendeten Partie: sonst beendete „Start“ womöglich die auf dem anderen Brett
    property int stufe: Number.isInteger(daten) ? daten : app.zustand.stand.wahl.stufe
    property string farbe: app.zustand.stand.wahl.farbe
    property bool ruecknahme: app.zustand.stand.wahl.ruecknahme
    property bool drehen: app.zustand.stand.wahl.drehen === true
    property int minuten: app.zustand.stand.wahl.minuten || 0
    property int bonus: app.zustand.stand.wahl.bonus || 0
    readonly property bool zuZweit: stufe === 0

    component Titel: Text {
        x: 48
        color: "black"
        font.pixelSize: 28
    }

    // Stufen ab "erste"
    component Stufen: Row {
        id: reihe
        property int erste: 1
        property int zahl: 1
        x: 48
        spacing: 24
        Repeater {
            model: reihe.zahl
            Knopf {
                required property int index
                readonly property int nr: reihe.erste + index
                objectName: "stufe-" + nr
                anteil: 6
                text: nr
                unter: Staerke.STUFEN[nr - 1].elo || ""
                gewaehlt: seite.stufe === nr
                onGetippt: seite.stufe = nr
            }
        }
    }

    Kopf { titel: "Neue Partie"; onZurueck: seite.app.zurueck() }

    Titel { y: 220; text: "Anfänger" }
    Stufen { y: 270; erste: 1; zahl: 5 }
    Titel { y: 420; text: "Engine-Elo" }
    Stufen { y: 470; erste: 6; zahl: 6 }
    Titel { y: 620; text: "Volle Stärke" }
    Stufen { y: 670; erste: 12; zahl: 1 }

    Titel { x: 342; y: 620; text: "Ohne Computer" }
    Knopf {
        objectName: "zu-zweit"
        x: 342
        y: 670
        anteil: 3
        text: "Zu zweit"
        gewaehlt: seite.zuZweit
        onGetippt: seite.stufe = 0
    }

    Titel { y: 820; text: seite.zuZweit ? "Brett drehen" : "Farbe" }
    Row {
        visible: seite.zuZweit
        x: 48
        y: 870
        spacing: 24
        Knopf {
            objectName: "drehen-aus"
            anteil: 3
            text: "Aus"
            gewaehlt: !seite.drehen
            onGetippt: seite.drehen = false
        }
        Knopf {
            objectName: "drehen-an"
            anteil: 3
            text: "An"
            gewaehlt: seite.drehen
            onGetippt: seite.drehen = true
        }
    }
    Row {
        visible: !seite.zuZweit
        x: 48
        y: 870
        spacing: 24
        Repeater {
            model: [["w", "Weiß"], ["b", "Schwarz"], ["zufall", "Zufall"]]
            Knopf {
                required property var modelData
                objectName: "farbe-" + modelData[0]
                anteil: 3
                text: modelData[1]
                gewaehlt: seite.farbe === modelData[0]
                onGetippt: seite.farbe = modelData[0]
            }
        }
    }

    Titel { y: 1020; text: "Bedenkzeit (Minuten)" }
    Row {
        x: 48
        y: 1070
        spacing: 24
        Repeater {
            model: Uhr.MINUTEN
            Knopf {
                required property int modelData
                objectName: "minuten-" + modelData
                anteil: 6
                text: modelData || "Ohne"
                gewaehlt: seite.minuten === modelData
                onGetippt: seite.minuten = modelData
            }
        }
    }

    // Mit Uhr gibt es keine Rücknahme.
    Titel { y: 1220; text: seite.minuten ? "Bonus je Zug (Sekunden)" : "Rücknahme erlaubt" }
    Row {
        visible: seite.minuten > 0
        x: 48
        y: 1270
        spacing: 24
        Repeater {
            model: Uhr.BONUS
            Knopf {
                required property int modelData
                objectName: "bonus-" + modelData
                anteil: 6
                text: modelData
                gewaehlt: seite.bonus === modelData
                onGetippt: seite.bonus = modelData
            }
        }
    }
    Row {
        visible: !seite.minuten
        x: 48
        y: 1270
        spacing: 24
        Knopf {
            objectName: "ruecknahme-aus"
            anteil: 3
            text: "Aus"
            gewaehlt: !seite.ruecknahme
            onGetippt: seite.ruecknahme = false
        }
        Knopf {
            objectName: "ruecknahme-an"
            anteil: 3
            text: "An"
            gewaehlt: seite.ruecknahme
            onGetippt: seite.ruecknahme = true
        }
    }

    Knopf {
        objectName: "start"
        x: 48
        y: 1560
        haupt: true
        text: "Start"
        onGetippt: {
            seite.app.zustand.neuePartie({
                stufe: seite.stufe, farbe: seite.farbe, ruecknahme: seite.ruecknahme, drehen: seite.drehen,
                minuten: seite.minuten, bonus: seite.bonus
            });
            seite.app.ersetze("SeitePartie");
        }
    }
}
