import QtQuick
import "../logik/regeln.js" as Regeln
import "../logik/notation.js" as Notation
import "../logik/auswertung.js" as Auswertung

// Bewertet eine beendete Partie Stellung für Stellung. Danach Übersicht (halbzug -1) oder Brett.
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand
    readonly property var partie: daten.partie
    readonly property bool zuZweit: partie.stufe === 0

    property var zuege: []          // die nachspielbaren Züge
    property var stellungen: []
    property var eintraege: []      // eine Bewertung je Stellung
    property int bewertet: 0        // eintraege.length, für den Balken
    property int gesichert: 0       // so viele sind gespeichert
    property bool geladen: false
    property bool rechnet: false
    property var bericht: null      // erst da, wenn alle Stellungen bewertet sind
    property var karten: []
    property string eroeffnung: ""

    property int halbzug: -1        // gezeigter Zug, 0 = Anfang
    property bool besser: true      // bei einem Fehler: Stellung davor mit Pfeil
    property int blatt: 0           // Seite der Fehlerliste

    readonly property string urteil: bericht && halbzug > 0 ? bericht.urteile[halbzug - 1] : ""
    readonly property bool davor: urteil !== "" && besser
    // Gezeigte Stellung; solange gerechnet wird, die letzte
    readonly property int stelle: !bericht ? stellungen.length - 1 : Math.max(0, davor ? halbzug - 1 : halbzug)
    readonly property var eigene: bericht ? bericht.fehler.filter(f => zuZweit || f.farbe === partie.farbe) : []
    readonly property int blaetter: Math.max(1, Math.ceil(eigene.length / 9))
    readonly property bool gemerkt: {
        const bekannt = {};
        zustand.stand.karten.forEach(k => bekannt[k.id] = true);
        return karten.every(k => bekannt[k.id]);
    }

    Component.onCompleted: {
        const nach = Regeln.spieleNach(partie.startFen, partie.zuege);
        zuege = nach.fehler < 0 ? partie.zuege : partie.zuege.slice(0, nach.fehler);
        stellungen = nach.stellungen;
        zustand.ladeAuswertung(partie.nr, alt => {
            eintraege = Auswertung.gespeichert(alt, zuege);
            bewertet = gesichert = eintraege.length;
            geladen = true;
            weiter();
        });
    }

    // Die nächste unbewertete Stellung; sind alle da, der Bericht
    function weiter() {
        if (eintraege.length > zuege.length) {
            fertig();
            return;
        }
        rechnet = true;
        const wunsch = { startFen: partie.startFen, zuege: zuege.slice(0, eintraege.length), knoten: 150000, linien: 3 };
        zustand.maschine.bewerte(wunsch, erg => {
            rechnet = false;
            if (!erg) {
                zustand.engineAus = true;
                return;
            }
            eintraege.push(Auswertung.eintrag(erg));
            bewertet = eintraege.length;
            if (bewertet - gesichert >= 10) sichere();
            weiter();
        });
    }

    function sichere() {
        if (eintraege.length <= gesichert) return;
        gesichert = eintraege.length;
        zustand.speichereAuswertung(partie.nr, { zuege: zuege.join(" "), stellungen: eintraege });
    }

    function fertig() {
        sichere();
        const b = Auswertung.bericht(zuege, stellungen, eintraege);
        karten = Auswertung.karten(partie, stellungen, eintraege, b);
        bericht = b;
        zustand.ladeDaten("eroeffnungen.txt", text => {
            const e = Auswertung.eroeffnung(text, stellungen);
            eroeffnung = e ? e.eco + " · " + e.name : "";
        });
    }

    function zeige(nr) {
        besser = true;
        halbzug = nr;
    }

    // "12. Sf3??" bzw. "12... Sf6"
    function zugText(nr) {
        return Notation.linie(stellungen[nr - 1], [zuege[nr - 1]], "de") + (Auswertung.ZEICHEN[bericht.urteile[nr - 1]] || "");
    }

    Connections {
        target: seite.zustand
        function onSeiteVerlassen() { seite.sichere(); }
        // Das Schachprogramm läuft wieder
        function onEngineAusChanged() {
            if (!seite.zustand.engineAus && seite.geladen && !seite.rechnet && !seite.bericht) Qt.callLater(seite.weiter);
        }
    }

    Kopf {
        titel: seite.halbzug < 0 ? "Auswertung" : seite.halbzug === 0 ? "Anfang" : seite.zugText(seite.halbzug)
        angabe: seite.halbzug < 0 ? seite.zustand.ergebnisText(seite.partie)
            : Auswertung.bewertungText(seite.eintraege[seite.stelle][0]).replace(/^(#?)-/, "$1−")
        wartet: !seite.geladen
        onZurueck: {
            seite.app.sperre();
            if (seite.halbzug < 0) seite.app.zurueck();
            else seite.halbzug = -1;
        }
    }

    Brett {
        visible: !seite.bericht || seite.halbzug >= 0
        stellung: seite.stellungen[seite.stelle] || null
        unten: seite.partie.farbe
        letzter: seite.stelle > 0 ? seite.zuege[seite.stelle - 1] : ""
        pfeile: seite.davor ? [Auswertung.besterZug(seite.eintraege[seite.stelle])] : []
        gesperrt: true
    }

    // Fortschritt
    Rectangle {
        objectName: "balken"
        visible: !seite.bericht && seite.geladen
        x: 48
        y: 1200
        width: 858
        height: 32
        color: "white"
        border.width: 3
        border.color: "black"
        Rectangle {
            objectName: "balken-stand"
            width: parent.width * seite.bewertet / (seite.zuege.length + 1)
            height: parent.height
            color: "black"
        }
    }

    // ---------- Übersicht ----------

    Item {
        visible: seite.bericht !== null && seite.halbzug < 0

        Text {
            objectName: "eroeffnung"
            x: 48
            y: 200
            width: 858
            height: 96
            text: seite.eroeffnung
            color: "black"
            font.pixelSize: 36
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }

        // Tabelle: links die Namen der Zeilen, dann Du und Computer, zu zweit Weiß und Schwarz
        Repeater {
            model: ["Genauigkeit", Auswertung.NAMEN.patzer, Auswertung.NAMEN.fehler, Auswertung.NAMEN.ungenau]
            Text {
                required property string modelData
                required property int index
                x: 48
                y: 352 + index * 56
                text: modelData
                color: "black"
                font.pixelSize: 36
            }
        }
        Repeater {
            model: seite.bericht ? [seite.partie.farbe, seite.partie.farbe === "w" ? "b" : "w"] : []
            Item {
                id: spalte
                required property string modelData
                required property int index
                readonly property var genau: seite.bericht.genauigkeit[modelData]
                readonly property var anzahl: seite.bericht.anzahl[modelData]
                x: index ? 906 : 640
                Text {
                    anchors.right: parent.left
                    y: 312
                    text: seite.zuZweit ? (spalte.index ? "Schwarz" : "Weiß") : spalte.index ? "Computer" : "Du"
                    color: "black"
                    font.pixelSize: 28
                }
                Repeater {
                    model: [spalte.genau === null ? "–" : Math.round(spalte.genau) + " %",
                            spalte.anzahl.patzer, spalte.anzahl.fehler, spalte.anzahl.ungenau]
                    Text {
                        required property var modelData
                        required property int index
                        objectName: index ? "" : spalte.index ? "genauigkeit-computer" : "genauigkeit-du"
                        anchors.right: parent.left
                        y: 352 + index * 56
                        text: modelData
                        color: "black"
                        font.pixelSize: 36
                    }
                }
            }
        }

        Column {
            y: 600
            Repeater {
                model: seite.eigene.slice(seite.blatt * 9, seite.blatt * 9 + 9)
                Zeile {
                    required property var modelData
                    objectName: "fehler-" + modelData.halbzug
                    height: 104
                    text: seite.zugText(modelData.halbzug)
                    rechts: Auswertung.NAMEN[modelData.urteil]
                    onGetippt: seite.zeige(modelData.halbzug)
                }
            }
        }

        Knopf {
            objectName: "ansehen"
            x: 48
            y: 1560
            anteil: 3
            text: "Ansehen"
            onGetippt: seite.zeige(0)
        }
        Knopf {
            objectName: "fehler-ueben"
            visible: seite.karten.length > 0
            x: 342
            y: 1560
            anteil: 3
            haupt: !seite.gemerkt
            text: seite.gemerkt ? "Gemerkt" : "Fehler üben"
            onGetippt: if (!seite.gemerkt) seite.zustand.neueKarten(seite.karten)
        }
        Knopf {
            objectName: "weitere"
            visible: seite.blaetter > 1
            x: 636
            y: 1560
            anteil: 3
            text: "Weitere"
            unter: seite.blatt + 1 + "/" + seite.blaetter
            onGetippt: seite.blatt = (seite.blatt + 1) % seite.blaetter
        }
    }

    // ---------- Durch die Partie ----------

    Item {
        visible: seite.halbzug >= 0

        Text {
            objectName: "urteil"
            visible: seite.urteil !== ""
            x: 48
            y: 1172
            width: 858
            text: seite.urteil ? Auswertung.NAMEN[seite.urteil] + " · besser "
                + Notation.linie(seite.stellungen[seite.halbzug - 1],
                                 [Auswertung.besterZug(seite.eintraege[seite.halbzug - 1])], "de") : ""
            color: "black"
            font.pixelSize: 36
            font.bold: true
            elide: Text.ElideRight
        }
        Text {
            objectName: "linie"
            visible: seite.urteil !== ""
            x: 48
            y: 1244
            width: 858
            // Zugnummer und Zug bleiben in einer Zeile
            text: seite.urteil ? Notation.linie(seite.stellungen[seite.halbzug - 1],
                                                seite.eintraege[seite.halbzug - 1][1].split(" "), "de").replace(/(\d\.) /g, "$1\u00a0") : ""
            color: "black"
            font.pixelSize: 36
            lineHeight: 1.15
            wrapMode: Text.WordWrap
            maximumLineCount: 4
            elide: Text.ElideRight
        }

        Knopf {
            objectName: "vor-zug"
            visible: seite.halbzug > 0
            x: 48
            y: 1560
            anteil: 3
            pfeil: -1
            onGetippt: seite.zeige(seite.halbzug - 1)
        }
        Knopf {
            objectName: "naechster-zug"
            visible: seite.halbzug < seite.zuege.length
            x: 342
            y: 1560
            anteil: 3
            pfeil: 1
            onGetippt: seite.zeige(seite.halbzug + 1)
        }
        Knopf {
            objectName: "umschalten"
            visible: seite.urteil !== ""
            x: 636
            y: 1560
            anteil: 3
            text: seite.besser ? "Gespielt" : "Besser"
            onGetippt: seite.besser = !seite.besser
        }
    }
}
