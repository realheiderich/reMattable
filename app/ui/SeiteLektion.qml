import QtQuick
import "../logik/regeln.js" as Regeln

// Eine Lektion, Schritt für Schritt: zeigen, zug, aufgaben, ausspielen. Daten: {id}
Item {
    id: seite
    property var app
    property var daten
    readonly property var zustand: app.zustand

    property var lektion: null
    property int nr: 0
    readonly property var schritt: lektion ? lektion.schritte[nr] : null
    readonly property string art: schritt ? schritt.art : ""

    // Schrittart "aufgaben"
    property var aufgaben: null     // null = wird geladen
    property int aufgabe: 0

    // Schrittart "ausspielen"
    property var stellungen: []
    property var gespielt: []
    property int eigene: 0          // eigene Züge
    property int neuFeld: -1        // Feld der umgewandelten Figur
    property bool rechnet: false
    property string antwort: ""
    property string ausgang: ""     // "", "ja", "nein"
    property string grund: ""

    Component.onCompleted: {
        lektion = zustand.lektionen().filter(l => l.id === daten.id)[0] || null;
        if (!lektion) return;
        const stand = zustand.lektion(lektion.id).schritt;
        beginne(stand < lektion.schritte.length ? stand : 0);
    }

    function beginne(i) {
        app.sperre();
        haltAn();
        aufgaben = null;
        aufgabe = 0;
        nr = i;
        if (art === "zeigen") brett.zeige(schritt.fen, schritt.zuege, schritt.pfeile, schritt.felder);
        else if (art === "zug") brett.stelleAuf(schritt.fen, "", schritt.linie, !!schritt.matt);
        else if (art === "aufgaben") holeAufgaben();
        else spieleAus();
    }

    function naechsterSchritt() {
        const zahl = lektion.schritte.length;
        const ende = nr + 1 >= zahl;
        zustand.setzeLektion(lektion.id, nr + 1, ende);
        if (ende) app.zurueck();
        else beginne(nr + 1);
    }

    function weiter() {
        app.sperre();
        if (brett.folge.length) {
            brett.vor();
        } else if (art === "aufgaben" && aufgabe + 1 < aufgaben.length) {
            aufgabe++;
            stelleAufgabe();
        } else {
            naechsterSchritt();
        }
    }

    // ---------- Aufgaben aus der Sammlung ----------

    function holeAufgaben() {
        const s = schritt;
        brett.leere("8/8/8/8/8/8/8/8 w - - 0 1", "w");
        const baender = [];
        for (let b = Math.floor(s.von / 100) * 100; b <= s.bis; b += 100)
            baender.splice(Math.floor(Math.random() * (baender.length + 1)), 0, b);
        const passt = a => a.wertung >= s.von && a.wertung <= s.bis && a.themen.indexOf(s.thema) >= 0;
        zustand.sammleAufgaben(baender, passt, s.anzahl * 4, liste => {
            const wahl = liste.slice();
            const genommen = [];
            while (genommen.length < s.anzahl && wahl.length)
                genommen.push(wahl.splice(Math.floor(Math.random() * wahl.length), 1)[0]);
            aufgaben = genommen.sort((a, b) => a.wertung - b.wertung);
            if (aufgaben.length) stelleAufgabe();
        });
    }

    function stelleAufgabe() {
        const a = aufgaben[aufgabe];
        brett.stelleAuf(a.fen, a.zuege[0], a.zuege.slice(1).map((z, i) => i % 2 ? z : [z]), true);
    }

    // ---------- Ausspielen ----------

    function spieleAus() {
        const s = Regeln.ausFen(schritt.fen);
        stellungen = [s];
        gespielt = [];
        eigene = 0;
        neuFeld = -1;
        ausgang = "";
        grund = "";
        brett.frei(schritt.fen, schritt.seite);
        if (s.amZug !== schritt.seite) rechne();
    }

    function haltAn() {
        rechnet = false;
        antwort = "";
        pause.stop();
        zustand.maschine.abbrechen();
    }

    function ziehe(uci) {
        const s = stellungen[stellungen.length - 1];
        const zug = Regeln.ausUci(s, uci);
        if (s.amZug === schritt.seite) {
            eigene++;
            if (zug.umw) neuFeld = zug.nach;
        }
        brett.setze(uci);
        stellungen = stellungen.concat([brett.stellung]);
        gespielt = gespielt.concat([uci]);
        pruefe();
    }

    // Remis (auch nur beanspruchbar) verfehlt jedes Ziel außer "remis".
    function pruefe() {
        const s = stellungen[stellungen.length - 1];
        const lage = Regeln.lage(stellungen);
        const amZug = s.amZug === schritt.seite;
        const remis = schritt.ziel === "remis";
        if (lage.ende === "matt") {
            ende(lage.sieger === schritt.seite, "matt");
        } else if (lage.ende || lage.antrag) {
            ende(remis, lage.ende || lage.antrag);
        } else if (schritt.ziel === "umwandlung" && neuFeld >= 0 && amZug) {
            // Gilt erst, wenn die neue Figur die Antwort überlebt hat.
            const figur = s.brett[neuFeld];
            const da = figur !== "" && Regeln.FARBE[figur] === schritt.seite;
            ende(da, da ? "" : "verloren");
        } else if (!amZug) {
            const letzter = eigene >= schritt.zuege;
            if (letzter && schritt.ziel === "matt") ende(false, "zugzahl");
            else if (letzter && schritt.ziel === "umwandlung" && neuFeld < 0) ende(false, "zugzahl");
            else if (letzter && remis) bewerte();
            else rechne();
        }
    }

    function ende(geschafft, warum) {
        haltAn();
        ausgang = geschafft ? "ja" : "nein";
        grund = warum;
        brett.status = "";
    }

    function rechne() {
        rechnet = true;
        antwort = "";
        brett.status = "";
        pause.restart();
        zustand.maschine.spiele({ startFen: schritt.fen, zuege: gespielt, stufe: 12, zufall: Math.random }, uci => {
            if (!uci) {
                ausgefallen();
                return;
            }
            antwort = uci;
            if (!pause.running) antworte();
        });
    }

    function antworte() {
        if (!antwort) return;
        const uci = antwort;
        antwort = "";
        rechnet = false;
        brett.status = "frei";
        ziehe(uci);
    }

    // Remis-Ziel nach der letzten Zugzahl: gehalten nur, wenn die Stellung nicht verloren ist.
    function bewerte() {
        rechnet = true;
        brett.status = "";
        zustand.maschine.bewerte({ startFen: schritt.fen, zuege: gespielt, knoten: 500000, linien: 1 }, erg => {
            if (!erg) {
                ausgefallen();
                return;
            }
            const bew = erg.linien[0].bew;
            const sicht = schritt.seite === "w" ? 1 : -1;
            const haelt = bew.matt !== null ? bew.matt * sicht > 0 : bew.cp * sicht > -200;
            ende(haelt, haelt ? "" : "verlust");
        });
    }

    function ausgefallen() {
        rechnet = false;
        zustand.engineAus = true;
    }

    function ausgangText() {
        const worte = { zugzahl: "Zu viele Züge", verloren: "Figur verloren", verlust: "Stellung verloren" };
        const warum = worte[grund] || zustand.grundText({ grund: grund });
        return (ausgang === "ja" ? "Geschafft" : "Nicht geschafft") + (warum ? " · " + warum : "");
    }

    Timer { id: pause; interval: brett.pause; onTriggered: seite.antworte() }

    // ---------- Anzeige ----------

    Kopf {
        titel: seite.lektion ? seite.lektion.titel : ""
        angabe: seite.lektion ? (seite.nr + 1) + "/" + seite.lektion.schritte.length : ""
        wartet: (seite.rechnet || (seite.art === "aufgaben" && seite.aufgaben === null)) && !seite.zustand.engineAus
        onZurueck: seite.app.zurueck()
    }

    Loesen {
        id: brett
        onGezogen: uci => seite.ziehe(uci)
    }

    Text {
        objectName: "text"
        x: 48
        y: 1172
        width: 858
        height: 298
        text: !seite.schritt ? ""
            : seite.art === "zug" && brett.fehler > 0 && brett.status === "dran" ? seite.schritt.hinweis || seite.schritt.text
            : seite.schritt.text
        color: "black"
        font.pixelSize: 36
        minimumPixelSize: 28
        fontSizeMode: Text.Fit
        lineHeight: 1.15
        wrapMode: Text.Wrap
    }

    Text {
        objectName: "status"
        x: 48
        y: 1470
        width: 858
        height: 70
        color: "black"
        font.pixelSize: 36
        font.bold: true
        fontSizeMode: Text.HorizontalFit
        verticalAlignment: Text.AlignVCenter
        text: {
            const dran = brett.stellung && brett.stellung.amZug === "w" ? "Weiß am Zug" : "Schwarz am Zug";
            const meldung = brett.falsch ? "Falsch" : brett.status === "geloest" ? "Richtig"
                : brett.status === "dran" ? (brett.letzter && brett.stelle > 0 ? "Richtig" : dran) : "";
            if (seite.art === "zug") return meldung;
            if (seite.art === "aufgaben") {
                if (seite.aufgaben === null) return "";
                if (!seite.aufgaben.length) return "Keine Aufgaben";
                return "Aufgabe " + (seite.aufgabe + 1) + "/" + seite.aufgaben.length + (meldung ? " · " + meldung : "");
            }
            if (seite.art !== "ausspielen") return "";
            return seite.ausgang ? seite.ausgangText()
                : "Zug " + Math.min(seite.eigene + 1, seite.schritt.zuege) + " von " + seite.schritt.zuege;
        }
    }

    Row {
        id: reihe
        x: 48
        y: 1560
        spacing: 24
        readonly property bool uebt: seite.art === "zug" || seite.art === "aufgaben"
        readonly property bool loesbar: uebt && brett.status === "dran" && brett.fehler >= (seite.art === "zug" ? 2 : 1)
        readonly property bool nochmal: seite.art === "ausspielen" || (seite.art === "zug" && brett.status === "zeigt")
        readonly property bool weiter: seite.art === "zeigen" || (uebt && (brett.status === "geloest" || brett.status === "zeigt"))
            || (seite.art === "aufgaben" && seite.aufgaben !== null && !seite.aufgaben.length)
            || (seite.art === "ausspielen" && seite.ausgang !== "")
        readonly property int zahl: (nochmal ? 1 : 0) + (weiter ? 1 : 0)

        Knopf {
            objectName: "loesung"
            visible: reihe.loesbar
            text: "Lösung"
            onGetippt: {
                seite.app.sperre();
                brett.loesung();
            }
        }
        Knopf {
            objectName: "nochmal"
            visible: reihe.nochmal
            anteil: reihe.zahl
            haupt: seite.ausgang === "nein"
            text: seite.art === "ausspielen" ? "Neustart" : "Nochmal"
            onGetippt: seite.beginne(seite.nr)
        }
        Knopf {
            objectName: "weiter"
            visible: reihe.weiter
            anteil: reihe.zahl || 1
            haupt: seite.ausgang !== "nein"
            text: "Weiter"
            onGetippt: seite.weiter()
        }
    }
}
