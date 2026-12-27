import QtQuick
import "../logik/regeln.js" as Regeln
import "../logik/lernen.js" as Lernen
import "../logik/auswertung.js" as Auswertung
import "../daten/themen.js" as Themen

// Eine Aufgabe. Daten: {modus: "ueben"} | {modus: "thema", thema} | {modus: "wiederholen"}
// Gewertet wird nur der erste Versuch.
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand
    readonly property bool wiederholt: daten.modus === "wiederholen"

    property var aufgabe: null      // Aufgabe der Sammlung oder Wiederholungskarte
    property bool laedt: true
    property bool gezaehlt: false
    property int aenderung: 0
    property int faellig: 0         // Karten, die noch dran sind

    Component.onCompleted: {
        if (wiederholt) nimmKarte();
        else suche();
    }

    function nimmKarte() {
        const karten = zustand.faelligeKarten();
        while (karten.length && !Regeln.ausFen(karten[0].fen)) zustand.entferneKarte(karten.shift().id);
        faellig = karten.length;
        stelle(karten[0] || null);
    }

    // Vom Band der eigenen Wertung aus nach außen, bis Ungesehenes im Bereich ±100 dabei ist
    function suche() {
        const wertung = zustand.stand.wertung ? zustand.stand.wertung.wert : 800;
        const thema = daten.thema || "";
        const gesehen = {};
        zustand.stand.gesehen.forEach(id => gesehen[id] = true);
        // Beim freien Üben streut der Ausgangspunkt, damit nicht immer dasselbe Band drankommt.
        const mitte = thema ? wertung : wertung - 100 + Math.random() * 200;
        const baender = [];
        for (let b = 400; b <= 2600; b += 100) baender.push(b);
        baender.sort((a, b) => Math.abs(a + 50 - mitte) - Math.abs(b + 50 - mitte));
        const passt = a => !gesehen[a.id] && (!thema || a.themen.indexOf(thema) >= 0);
        zustand.sammleAufgaben(baender, passt, 1, liste => {
            if (liste.length) stelle(Lernen.naechste(liste, { wert: wertung }, [], Math.random));
            else zustand.sammleAufgaben(baender, a => !thema || a.themen.indexOf(thema) >= 0, 1,
                alte => stelle(Lernen.naechste(alte, { wert: wertung }, [], Math.random)));
        });
    }

    // Aufgabe der Sammlung mit "zuege" oder Karte aus einer eigenen Partie mit "gut"
    function stelle(a) {
        aufgabe = a;
        laedt = false;
        if (!a) return;
        if (a.zuege) {
            brett.stelleAuf(a.fen, a.zuege[0], a.zuege.slice(1).map((z, i) => i % 2 ? z : [z]), true);
            return;
        }
        brett.stelleAuf(a.fen, "", [a.gut], true);
        brett.letzter = a.letzter || "";
        if (a.gespielt && a.wert !== undefined) brett.pruefe = pruefeZug;
    }

    // Eigene Partie: das Schachprogramm entscheidet, ob ein Zug genügt, der nicht auf der Karte steht.
    function pruefeZug(uci, fertig) {
        if (uci === aufgabe.gespielt) {
            fertig(false);
            return;
        }
        if (zustand.engineTot) {
            brett.status = "dran";
            return;
        }
        zustand.maschine.bewerte({ startFen: aufgabe.fen, zuege: [uci], knoten: 150000, linien: 1 }, erg => {
            if (erg) {
                fertig(Auswertung.auchGut(aufgabe, uci, erg.linien[0].bew));
            } else {
                zustand.engineAus = true;
                brett.status = "dran";
            }
        });
    }

    Connections {
        target: seite.zustand
        function onEngineTotChanged() {
            if (!seite.zustand.engineTot || brett.status !== "prueft") return;
            seite.zustand.maschine.abbrechen();
            brett.status = "dran";
        }
    }

    function zaehle(richtig) {
        if (gezaehlt) return;
        gezaehlt = true;
        if (wiederholt) {
            zustand.wiederhole(aufgabe.id, richtig);
            faellig = zustand.faelligeKarten().length;
        } else {
            aenderung = zustand.werteAufgabe(aufgabe, richtig);
        }
    }

    function weiter() {
        app.sperre();
        if (brett.folge.length) brett.vor();
        else if (wiederholt && !faellig) app.zurueck();
        else app.ersetze("SeiteAufgabe", daten);
    }

    Kopf {
        titel: seite.wiederholt ? "Wiederholen" : seite.daten.thema ? Themen.THEMEN[seite.daten.thema] || "Üben" : "Üben"
        angabe: seite.wiederholt ? (seite.faellig ? "Noch " + seite.faellig : "")
            : seite.zustand.stand.wertung ? "Wertung " + seite.zustand.stand.wertung.wert : ""
        wartet: seite.laedt || (brett.status === "prueft" && !seite.zustand.engineAus)
        onZurueck: seite.app.zurueck()
    }

    Loesen {
        id: brett
        onFalschGezogen: seite.zaehle(false)
        onGeloest: seite.zaehle(true)
    }

    Text {
        objectName: "status"
        x: 48
        y: 1172
        width: 858
        height: 80
        color: "black"
        font.pixelSize: 48
        verticalAlignment: Text.AlignVCenter
        text: {
            if (seite.laedt) return "";
            if (!seite.aufgabe) return seite.wiederholt ? "Nichts fällig" : "Keine Aufgaben";
            if (brett.falsch) return "Falsch";
            if (brett.status === "geloest") return "Gelöst";
            if (brett.status === "zeigt") return "Lösung";
            if (brett.status !== "dran") return "";
            if (brett.stelle > 0) return "Richtig";
            return brett.stellung.amZug === "w" ? "Weiß am Zug" : "Schwarz am Zug";
        }
    }

    // Nach dem Lösen: Wertungsänderung und Themen
    Column {
        x: 48
        y: 1268
        width: 858
        spacing: 16
        visible: brett.status === "geloest" || (brett.status === "zeigt" && !brett.folge.length)
        Text {
            objectName: "aenderung"
            visible: !seite.wiederholt && seite.gezaehlt
            text: (seite.aenderung > 0 ? "+" : seite.aenderung < 0 ? "−" : "±") + Math.abs(seite.aenderung)
            color: "black"
            font.pixelSize: 36
        }
        // Je Thema ein Text, damit kein Name umbricht. "Matt" fehlt: "Matt in …" steht immer dabei.
        Flow {
            objectName: "themen-der-aufgabe"
            readonly property var namen: seite.aufgabe && seite.aufgabe.themen
                ? seite.aufgabe.themen.filter(t => t !== "mate" && Themen.THEMEN[t]).map(t => Themen.THEMEN[t]) : []
            readonly property string text: namen.join(" · ")
            width: parent.width
            spacing: 8
            Repeater {
                model: parent.namen
                Text {
                    required property string modelData
                    required property int index
                    text: modelData + (index < parent.namen.length - 1 ? " ·" : "")
                    color: "black"
                    font.pixelSize: 28
                }
            }
        }
    }

    Row {
        x: 48
        y: 1560
        spacing: 24
        Knopf {
            objectName: "loesung"
            visible: brett.status === "dran" && brett.fehler > 0
            text: "Lösung"
            onGetippt: {
                seite.app.sperre();
                seite.zaehle(false);
                brett.loesung();
            }
        }
        Knopf {
            objectName: "weiter"
            visible: !seite.laedt && seite.aufgabe !== null && (brett.status === "geloest" || brett.status === "zeigt")
            haupt: true
            text: "Weiter"
            onGetippt: seite.weiter()
        }
    }
}
