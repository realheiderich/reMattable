import QtQuick
import "../logik/regeln.js" as Regeln
import "../logik/notation.js" as Notation

// Laufende oder eben beendete Partie gegen den Computer oder zu zweit; der Stand liegt in zustand.partie.
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand
    readonly property var partie: zustand.partie

    property var stellungen: []     // alle seit Beginn
    property var texte: []          // Züge in deutscher Notation; frühe können fehlen
    property var lage: ({ ende: "", antrag: "" })
    property bool rechnet: false
    property bool fragt: false      // Rückfrage zum Aufgeben
    property string antwort: ""     // Zug des Computers, der noch auf die Pause wartet

    readonly property bool zuZweit: partie.stufe === 0
    readonly property string dran: stellungen.length ? stellungen[stellungen.length - 1].amZug : ""
    readonly property bool amZug: dran !== "" && (zuZweit || dran === partie.farbe)
    // Spielt der Mensch Schwarz, gehört der erste Zug dem Computer.
    readonly property bool hatGezogen: partie.zuege.length > (partie.farbe === "w" ? 0 : 1)

    Component.onCompleted: {
        const nach = Regeln.spieleNach(partie.startFen, partie.zuege);
        if (nach.fehler >= 0) zustand.setzeZuege(partie.zuege.slice(0, nach.fehler));   // beschädigter Rest
        zeige(nach.stellungen);
    }

    // Wechselt zu diesen Stellungen; nur fehlende Zugtexte werden berechnet, und nur die sichtbaren.
    function zeige(neue) {
        const zahl = neue.length - 1;
        const t = texte.slice(0, zahl);
        for (let i = liste.erster(zahl) * 2; i < zahl; i++)
            if (!t[i]) t[i] = Notation.san(neue[i], Regeln.ausUci(neue[i], partie.zuege[i]), "de");
        texte = t;
        stellungen = neue;
        lage = Regeln.lage(neue);
        uhren.beginne();
        if (partie.ergebnis) return;
        if (lage.ende) zustand.beendePartie(lage.sieger ? (lage.sieger === "w" ? "1-0" : "0-1") : "1/2-1/2", lage.ende);
        else if (!amZug) rechne();
    }

    function ziehe(uci) {
        uhren.zaehle();
        if (partie.ergebnis) return;    // eben abgelaufen
        const s = stellungen[stellungen.length - 1];
        const zug = Regeln.ausUci(s, uci);
        zustand.setzeZugUndUhr(partie.zuege.concat([uci]), uhren.stand(true));
        zeige(stellungen.concat([Regeln.ziehe(s, zug)]));
    }

    function rechne() {
        rechnet = true;
        antwort = "";
        pause.restart();
        const wunsch = { startFen: partie.startFen, zuege: partie.zuege, stufe: partie.stufe, zufall: Math.random };
        if (partie.uhr) wunsch.rest = uhren.rest;
        zustand.maschine.spiele(wunsch, uci => {
            if (!uci) {
                rechnet = false;
                zustand.engineAus = true;
                return;
            }
            antwort = uci;
            if (!pause.running) antworte();
        });
    }

    function antworte() {
        if (!antwort) return;
        const uci = antwort;
        haltAn();
        ziehe(uci);
    }

    function haltAn() {
        rechnet = false;
        antwort = "";
        pause.stop();
        zustand.maschine.abbrechen();
    }

    function haltUhrFest() {
        if (!uhren.laeuft) return;
        uhren.nimmZeit();
        zustand.setzeZugUndUhr(partie.zuege, uhren.stand(false));
        uhren.beginne();
    }

    // Wer am Zug ist, verliert; kann der andere gar nicht mehr mattsetzen, ist es remis.
    function zeitAbgelaufen() {
        const gegner = dran === "w" ? "b" : "w";
        const sieg = Regeln.kannMattsetzen(stellungen[stellungen.length - 1], gegner);
        beende(!sieg ? "1/2-1/2" : gegner === "w" ? "1-0" : "0-1", "zeit");
    }

    function beende(ergebnis, grund) {
        haltAn();
        haltUhrFest();
        zustand.beendePartie(ergebnis, grund);
    }

    // Bis zur letzten Stellung, in der der Mensch am Zug war; zu zweit nur den letzten Zug
    function nimmZurueck() {
        app.sperre();
        const zahl = partie.zuege.length - (amZug && !zuZweit ? 2 : 1);
        haltAn();
        zustand.setzeZuege(partie.zuege.slice(0, zahl));
        zeige(stellungen.slice(0, zahl + 1));
    }

    // Läuft das Schachprogramm wieder, holt es den ausgefallenen Zug nach.
    Connections {
        target: seite.zustand
        function onEngineAusChanged() {
            if (!seite.zustand.engineAus) Qt.callLater(seite.hole);
        }
        function onSeiteVerlassen() { seite.haltUhrFest(); }
    }

    function hole() {
        if (partie.ergebnis === "" && !amZug && !rechnet) rechne();
    }

    // Damit der eigene Zug zu sehen ist, bevor die Antwort kommt
    Timer { id: pause; interval: 700; onTriggered: seite.antworte() }

    Kopf {
        titel: seite.partie.ergebnis === "" ? seite.zustand.gegnerText(seite.partie)
            : seite.zustand.ergebnisText(seite.partie) + (seite.partie.grund ? " · " + seite.zustand.grundText(seite.partie) : "")
        angabe: !seite.zuZweit || seite.partie.ergebnis !== "" ? "" : seite.dran === "w" ? "Weiß am Zug" : "Schwarz am Zug"
        wartet: seite.rechnet && !seite.zustand.engineAus
        onZurueck: seite.app.zurueck()
    }

    Brett {
        stellung: seite.stellungen.length ? seite.stellungen[seite.stellungen.length - 1] : null
        unten: seite.partie.drehen && seite.dran ? seite.dran : seite.partie.farbe
        letzter: seite.partie.zuege.length ? seite.partie.zuege[seite.partie.zuege.length - 1] : ""
        gesperrt: !seite.amZug || seite.partie.ergebnis !== ""
        onZug: uci => {
            seite.fragt = false;
            if (seite.partie.drehen) seite.app.sperre();    // unter dem Finger liegt gleich ein anderes Feld
            seite.ziehe(uci);
        }
    }

    // Der erste Zug beider Seiten ist frei. Fällt das Schachprogramm aus, steht die Uhr des Computers.
    Uhren {
        id: uhren
        visible: zeiten !== null
        zeiten: seite.partie.uhr || null
        seiten: seite.partie.farbe === "w" ? ["w", "b"] : ["b", "w"]
        namen: seite.zuZweit ? ["Weiß", "Schwarz"] : ["Du", "Computer"]
        dran: seite.dran
        laeuft: zeiten !== null && seite.partie.ergebnis === "" && seite.partie.zuege.length > 1
            && (seite.amZug || !seite.zustand.engineAus)
        onAbgelaufen: seite.zeitAbgelaufen()
    }

    // Zwei Spalten zu sechs Zügen, unter den Uhren fünf. Ist die rechte voll, rückt sie nach links: so ändert sich je Zug nur ein Text.
    Item {
        id: liste
        x: 48
        y: seite.partie.uhr ? 1256 : 1172
        readonly property int reihen: seite.partie.uhr ? 5 : 6
        readonly property int ab: erster(seite.texte.length)
        function erster(halbzuege) {
            return Math.max(0, Math.ceil(Math.ceil(halbzuege / 2) / reihen) - 2) * reihen;
        }
        Repeater {
            model: liste.reihen * 2
            Item {
                id: zeile
                required property int index
                readonly property int nr: liste.ab + index
                visible: nr * 2 < seite.texte.length
                x: index < liste.reihen ? 0 : 441
                y: index % liste.reihen * 60
                Text {
                    anchors.baseline: parent.top
                    anchors.baselineOffset: 35
                    text: zeile.nr + 1 + "."
                    color: "black"
                    font.pixelSize: 28
                }
                Repeater {
                    model: 2
                    Text {
                        required property int index
                        objectName: "zug-" + (zeile.nr * 2 + index + 1)
                        anchors.baseline: parent.top
                        anchors.baselineOffset: 35
                        x: 72 + index * 172
                        width: 164
                        text: seite.texte[zeile.nr * 2 + index] || ""
                        color: "black"
                        font.pixelSize: 36
                        minimumPixelSize: 28
                        fontSizeMode: Text.HorizontalFit
                    }
                }
            }
        }
    }

    Item {
        x: 48
        y: 1560
        visible: seite.partie.ergebnis === "" && !seite.fragt
        Knopf {
            objectName: "aufgeben"
            anteil: 3
            text: seite.zuZweit ? "Beenden" : "Aufgeben"
            onGetippt: seite.fragt = true
        }
        Knopf {
            objectName: "remis"
            visible: seite.amZug && seite.lage.antrag !== ""
            x: 294
            anteil: 3
            text: "Remis"
            onGetippt: seite.beende("1/2-1/2", seite.lage.antrag)
        }
        Knopf {
            objectName: "zuruecknehmen"
            visible: seite.partie.ruecknahme && seite.hatGezogen
            x: 588
            anteil: 3
            text: "Zug zurück"
            onGetippt: seite.nimmZurueck()
        }
    }

    // „Nein“ liegt, wo eben „Aufgeben“ war: doppeltes Tippen gibt nicht auf.
    Row {
        x: 48
        y: 1560
        spacing: 24
        visible: seite.partie.ergebnis === "" && seite.fragt && !seite.zuZweit
        Knopf {
            objectName: "aufgeben-nein"
            anteil: 2
            text: "Nein"
            onGetippt: seite.fragt = false
        }
        Knopf {
            objectName: "aufgeben-ja"
            anteil: 2
            haupt: true
            text: "Ja, aufgeben"
            onGetippt: seite.beende(seite.partie.farbe === "w" ? "0-1" : "1-0", "aufgabe")
        }
    }

    // Zu zweit: aufgeben kann, wer am Zug ist.
    Row {
        x: 48
        y: 1560
        spacing: 24
        visible: seite.partie.ergebnis === "" && seite.fragt && seite.zuZweit
        Knopf {
            objectName: "beenden-nein"
            anteil: 3
            text: "Weiterspielen"
            onGetippt: seite.fragt = false
        }
        Knopf {
            objectName: "remis-vereinbart"
            anteil: 3
            text: "Remis"
            onGetippt: seite.beende("1/2-1/2", "vereinbart")
        }
        Knopf {
            objectName: "gibt-auf"
            anteil: 3
            text: seite.dran === "w" ? "Weiß gibt auf" : "Schwarz gibt auf"
            onGetippt: seite.beende(seite.dran === "w" ? "0-1" : "1-0", "aufgabe")
        }
    }

    Row {
        x: 48
        y: 1560
        spacing: 24
        visible: seite.partie.ergebnis !== ""
        Knopf {
            objectName: "neue-partie"
            anteil: 2
            text: "Neue Partie"
            onGetippt: seite.app.ersetze("SeiteNeuePartie", seite.partie.stufe)
        }
        Knopf {
            objectName: "auswerten"
            anteil: 2
            haupt: true
            text: "Auswerten"
            onGetippt: seite.app.gehe("SeiteAuswertung", { partie: seite.partie })
        }
    }
}
