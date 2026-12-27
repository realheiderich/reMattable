import QtQuick
import "../logik/regeln.js" as Regeln

// Brett mit Ablauf für Lektionen und Aufgaben: Stellung lösen, Züge vorführen oder frei ziehen.
// status: "" leer, "wartet" Gegner zieht, "dran", "prueft", "geloest", "zeigt" (folge wird mit vor() gezeigt), "frei".
Item {
    id: teil
    objectName: "loesen"
    width: 954
    height: 1150

    property var stellung: null
    property string letzter: ""
    property string unten: "w"
    property var pfeile: []
    property var felder: []
    property string status: ""
    property var linie: []          // [[erlaubt], antwort, [erlaubt], …]
    property int stelle: 0
    property bool mattZaehlt: false // jedes Matt löst
    property var pruefe: null       // pruefe(uci, fertig(gut)) entscheidet über Züge, die nicht in der Liste stehen
    property int fehler: 0
    property bool falsch: false     // der letzte Versuch war falsch
    property var folge: []          // noch zu zeigende Züge
    property int pause: 700         // bis der Gegner zieht

    signal falschGezogen()
    signal geloest()
    signal gezogen(string uci)      // nur bei "frei"

    function leere(fen, seite) {
        uhr.stop();
        status = "";
        letzter = "";
        pfeile = [];
        felder = [];
        folge = [];
        linie = [];
        stelle = 0;
        fehler = 0;
        falsch = false;
        pruefe = null;
        unten = seite;
        stellung = Regeln.ausFen(fen);
    }

    // Vorführen: Diagramm mit Zeichen, Züge einzeln über vor()
    function zeige(fen, zuege, neuePfeile, neueFelder) {
        leere(fen, "w");
        pfeile = neuePfeile || [];
        felder = neueFelder || [];
        folge = zuege || [];
        status = "zeigt";
    }

    // Mit "vorzug" zieht erst der Gegner, dann ist man selbst dran.
    function stelleAuf(fen, vorzug, neueLinie, matt) {
        const amZug = fen.split(" ")[1];
        leere(fen, vorzug === "" ? amZug : amZug === "w" ? "b" : "w");
        linie = neueLinie;
        mattZaehlt = matt;
        if (vorzug === "") {
            status = "dran";
        } else {
            status = "wartet";
            uhr.zug = vorzug;
            uhr.restart();
        }
    }

    function frei(fen, seite) {
        leere(fen, seite);
        status = "frei";
    }

    // Führt einen geprüften Zug aus; false, wenn er hier nicht geht
    function setze(uci) {
        const zug = Regeln.ausUci(stellung, uci);
        if (!zug) return false;
        pfeile = [];
        felder = [];
        letzter = uci;
        stellung = Regeln.ziehe(stellung, zug);
        return true;
    }

    function vor() {
        if (!folge.length) return;
        const uci = folge[0];
        folge = folge.slice(1);
        if (!setze(uci)) folge = [];
    }

    // Zeigt den Rest der Lösung, den ersten Zug sofort
    function loesung() {
        const rest = [];
        for (let i = stelle; i < linie.length; i++) rest.push(i % 2 ? linie[i] : linie[i][0]);
        uhr.stop();
        status = "zeigt";
        falsch = false;
        folge = rest;
        vor();
    }

    function zieht(uci) {
        if (status === "frei") {
            gezogen(uci);
            return;
        }
        const nach = Regeln.ziehe(stellung, Regeln.ausUci(stellung, uci));
        const matt = Regeln.lage([nach]).ende === "matt";
        const richtig = linie[stelle].indexOf(uci) >= 0 || (matt && mattZaehlt);
        if (richtig || !pruefe) {
            urteile(uci, richtig, matt);
            return;
        }
        falsch = false;
        status = "prueft";
        pruefe(uci, gut => {
            status = "dran";
            urteile(uci, gut, false);
        });
    }

    function urteile(uci, richtig, matt) {
        if (!richtig) {
            fehler++;
            falsch = true;
            falschGezogen();
            return;
        }
        falsch = false;
        setze(uci);
        if (matt || stelle + 1 >= linie.length) {
            loese();
        } else {
            status = "wartet";
            uhr.zug = linie[stelle + 1];
            uhr.restart();
        }
    }

    function loese() {
        status = "geloest";
        geloest();
    }

    // Zug des Gegners
    Timer {
        id: uhr
        property string zug: ""
        interval: teil.pause
        onTriggered: {
            const antwort = teil.letzter !== "" || teil.stelle > 0;   // sonst war es der Vorzug
            if (antwort) teil.stelle += 2;
            // Passt die Antwort nicht (anderer erlaubter Zug), ist die Aufgabe damit erledigt.
            if (teil.setze(zug) && teil.stelle < teil.linie.length) teil.status = "dran";
            else teil.loese();
        }
    }

    Brett {
        stellung: teil.stellung
        unten: teil.unten
        letzter: teil.letzter
        pfeile: teil.pfeile
        felder: teil.felder
        gesperrt: teil.status !== "dran" && teil.status !== "frei"
        onZug: uci => teil.zieht(uci)
    }
}
