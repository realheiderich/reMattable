import QtQuick
import "../logik/sicherung.js" as Sicherung

// Spielstand: in die reMarkable-Cloud sichern, von dort zurückholen, Lernstand zurücksetzen
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand
    property bool sucht: false
    property bool gesucht: false
    property var fund: null
    property bool aelteste: false       // vor dem Fund gibt es keine
    property bool fragt: false          // Rückfrage zum Zurücksetzen

    // vor = 0 sucht die neueste
    function suche(vor) {
        if (sucht || zustand.sichert) return;
        sucht = true;
        fragt = false;
        zustand.sucheSicherung(vor, s => {
            sucht = false;
            gesucht = true;
            aelteste = vor > 0 && !s;
            if (!aelteste) fund = s;
            app.sperre();
        });
    }

    Kopf {
        titel: "Spielstand"
        wartet: seite.zustand.sichert || seite.sucht
        onZurueck: seite.app.zurueck()
    }

    Column {
        y: 196

        Zeile {
            objectName: "sichern"
            text: "Jetzt sichern"
            rechts: seite.zustand.sicherungFehlt ? "Fehlgeschlagen"
                : seite.zustand.stand.sicherung ? Sicherung.datum(seite.zustand.stand.sicherung.zeit) : ""
            onGetippt: if (!seite.sucht) seite.zustand.sichere()
        }
        Zeile {
            objectName: "zurueckholen"
            text: "Zurückholen"
            rechts: seite.gesucht && !seite.fund ? "Keine gefunden" : ""
            onGetippt: seite.suche(0)
        }
        Zeile {
            objectName: "zuruecksetzen"
            text: "Lernstand zurücksetzen"
            onGetippt: {
                if (seite.sucht || seite.zustand.sichert) return;
                seite.fund = null;
                seite.gesucht = false;
                seite.fragt = true;
                seite.app.sperre();
            }
        }
    }

    Column {
        visible: seite.fund !== null
        x: 48
        y: 1300
        width: 858
        spacing: 16

        Text {
            objectName: "fund"
            width: parent.width
            text: seite.fund ? Qt.formatDateTime(new Date(seite.fund.zeit), "dd.MM.yyyy, HH:mm") + " · Partien: "
                + (seite.fund.inhalte.partien || "").split("\n").filter(z => z !== "").length : ""
            color: "black"
            font.pixelSize: 48
            minimumPixelSize: 28
            fontSizeMode: Text.HorizontalFit
        }
        Text {
            width: parent.width
            text: "Ersetzt Partien und Lernstand auf diesem Gerät."
            color: "black"
            font.pixelSize: 36
            wrapMode: Text.WordWrap
        }
    }

    Text {
        visible: seite.fragt
        x: 48
        y: 1300
        width: 858
        text: "Löscht Wertung, Lektionen und Wiederholungen. Partien bleiben."
        color: "black"
        font.pixelSize: 36
        wrapMode: Text.WordWrap
    }

    Knopf {
        objectName: "abbrechen"
        visible: seite.fund !== null || seite.fragt
        x: 48
        y: 1560
        anteil: 3
        text: "Abbrechen"
        onGetippt: {
            seite.fund = null;
            seite.gesucht = seite.fragt = false;
        }
    }
    Knopf {
        objectName: "aeltere"
        visible: seite.fund !== null && !seite.aelteste
        x: 342
        y: 1560
        anteil: 3
        text: "Ältere"
        onGetippt: seite.suche(seite.fund.zeit)
    }
    Knopf {
        objectName: "ersetzen"
        visible: seite.fund !== null
        x: 636
        y: 1560
        anteil: 3
        haupt: true
        text: "Ersetzen"
        onGetippt: {
            if (seite.sucht) return;
            seite.zustand.stelleWiederHer(seite.fund);
            seite.app.zurueck();
        }
    }
    Knopf {
        objectName: "zuruecksetzen-ja"
        visible: seite.fragt
        x: 636
        y: 1560
        anteil: 3
        haupt: true
        text: "Zurücksetzen"
        onGetippt: {
            if (seite.zustand.sichert) return;      // scheitert sie, wäre sonst alles weg
            seite.zustand.setzeLernstandZurueck();
            seite.app.zurueck();
        }
    }
}
