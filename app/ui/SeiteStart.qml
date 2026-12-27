import QtQuick
import "../logik/sicherung.js" as Sicherung

Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand

    // Der Pfeil schließt die App, aber nicht beim zweiten Tippen auf den Pfeil der vorigen Seite.
    Timer { id: frisch; interval: 1000; running: true }
    Kopf {
        titel: "reMattable"
        onZurueck: if (!frisch.running) seite.app.schliesse()
    }

    Column {
        y: 196

        Repeater {
            model: seite.zustand.laufende
            Zeile {
                required property var modelData
                objectName: modelData.stufe ? "start-weiterspielen" : "start-zu-zweit"
                text: "Weiterspielen"
                rechts: seite.zustand.gegnerText(modelData) + " · Zug " + (Math.floor(modelData.zuege.length / 2) + 1)
                onGetippt: {
                    seite.zustand.brett = seite.zustand.brettVon(modelData);
                    seite.app.gehe("SeitePartie");
                }
            }
        }
        Zeile {
            id: lernen
            objectName: "start-lernen"
            text: "Lernen"
            onGetippt: seite.app.gehe("SeiteLektionen")
            Component.onCompleted: {
                const naechste = seite.zustand.naechsteLektion();
                if (naechste) rechts = naechste.titel;
            }
        }
        Zeile {
            objectName: "start-aufgaben"
            text: "Aufgaben"
            onGetippt: seite.app.gehe("SeiteAufgaben")
            Component.onCompleted: {
                const faellig = seite.zustand.faelligeKarten().length, wertung = seite.zustand.stand.wertung;
                rechts = faellig ? faellig + " fällig" : wertung ? "Wertung " + wertung.wert : "";
            }
        }
        Zeile {
            objectName: "start-spielen"
            text: "Spielen"
            onGetippt: seite.app.gehe("SeiteNeuePartie")
        }
        Zeile {
            objectName: "start-partien"
            text: "Partien"
            onGetippt: seite.app.gehe("SeitePartien")
        }
        Zeile {
            objectName: "start-sicherung"
            text: "Spielstand"
            rechts: seite.zustand.stand.sicherung ? "Gesichert " + Sicherung.datum(seite.zustand.stand.sicherung.zeit) : ""
            onGetippt: seite.app.gehe("SeiteSicherung")
        }
    }
}
