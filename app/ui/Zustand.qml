import QtQuick
import net.asivery.AppLoad 1.0
import "../logik/regeln.js" as Regeln
import "../logik/notation.js" as Notation
import "../logik/lernen.js" as Lernen
import "../logik/maschine.js" as Maschine
import "../logik/sicherung.js" as Sicherung
import "../logik/uhr.js" as Uhr

// Hält alles, was bleiben muss, und spricht mit dem Hintergrundprogramm.
// "stand" und "bretter" nie direkt ändern, sondern über die Funktionen hier: sie speichern sofort.
Item {
    id: zustand

    property bool bereit: false         // Stand und laufende Partie sind geladen
    property bool engineAus: false      // Schachprogramm antwortet nicht mehr
    property bool engineTot: false      // … und läuft auch nicht
    property var maschine: Maschine.neu(text => kanal.sendMessage(1, text))
    property var stand: neuerStand()
    // Je Brett die laufende oder zuletzt beendete Partie; der Name ist auch der Dateiname. Beide können zugleich laufen.
    property var bretter: ({ partie: null, zuzweit: null })
    property string brett: "partie"     // das gezeigte: "partie" = gegen den Computer
    readonly property var partie: bretter[brett]
    readonly property var laufende: [bretter.partie, bretter.zuzweit].filter(p => p !== null && p.ergebnis === "")
    readonly property bool laeuft: partie !== null && partie.ergebnis === ""
    readonly property string meldung: stumm ? "Start fehlgeschlagen. App neu öffnen."
        : engineAus ? "Schachprogramm ausgefallen. App neu öffnen."
        : Object.keys(ungesichert).length ? "Speichern fehlgeschlagen" : ""

    property bool stumm: false
    property var ungesichert: ({})      // Name -> true, wenn das letzte Speichern scheiterte
    property bool verbunden: false
    property var wartende: ({})         // name -> {teile, stueck, fertig: []}
    property int runde: 0               // zählt Seitenwechsel
    property var archiv: null           // beendete Partien, älteste zuerst; null = noch nicht geladen
    property var archivRufe: null       // wer auf das Archiv wartet
    property var lektionenGeladen: null
    property var aufgabenGeladen: ({ band: -1, liste: [] })

    AppLoad {
        id: kanal
        applicationID: "schach"
        onMessageReceived: (typ, inhalt) => zustand.empfange(typ, inhalt)
    }

    Timer {
        interval: 10000
        running: !zustand.bereit
        onTriggered: zustand.stumm = true
    }

    // ---------- Hintergrundprogramm ----------

    function empfange(typ, inhalt) {
        if (typ === 100) {
            verbinde();
        } else if (typ === 101) {
            if (inhalt.indexOf("bestmove") >= 0) engineAus = false;     // die Begrüßung beim Start zählt nicht
            maschine.empfange(inhalt);
        } else if (typ === 102) {
            const name = inhalt.split("\n")[0], neu = Object.assign({}, ungesichert);
            delete neu[name];
            if (name !== inhalt) neu[name] = true;
            ungesichert = neu;
        } else if (typ === 103) {
            empfangeTeil(inhalt);
        } else if (typ === 105) {
            if (sicherungSchritt === 1) fuehreEin(inhalt);
        } else if (typ === 104) {
            engineAus = engineTot = inhalt !== "neu";
            if (!engineTot) maschine.neuGestartet();
        }
    }

    // "bereit" kann mehrfach kommen; dabei startet auch ein ausgefallenes Schachprogramm wieder.
    function verbinde() {
        const tot = engineTot;
        engineAus = engineTot = false;
        if (tot) maschine.neuGestartet();
        if (verbunden) return;
        verbunden = true;
        let ohneOrdner = false;
        lade("stand", (text, unlesbar) => {
            const o = liesObjekt(text);
            if (text && !o) speichere("stand-unlesbar", text);  // sonst überschreibt ihn das zweite Speichern
            stand = gueltigerStand(o);
            ohneOrdner = !stand.ordner && !unlesbar;    // ein unlesbarer Stand wird nicht von selbst überschrieben
        });
        const geladen = {};
        lade("partie", text => geladen.partie = gueltigePartie(liesObjekt(text)));
        lade("zuzweit", text => {
            geladen.zuzweit = gueltigePartie(liesObjekt(text));
            bretter = geladen;
            stumm = false;
            bereit = true;
            if (ohneOrdner) mitOrdner(() => {});
            if (stand.sicherung) sicherungFaellig.start();
        });
    }

    signal seiteVerlassen()     // letzte Gelegenheit für die alte Seite, etwas zu speichern

    // Vor jedem Seitenwechsel: was die alte Seite angefordert hat, verfällt.
    function seiteWechselt() {
        seiteVerlassen();
        runde++;
        maschine.abbrechen();
    }

    function nurDieseSeite(fertig) {
        const r = runde;
        return wert => { if (r === runde) fertig(wert); };
    }

    // fertig(text) oder fertig(null), wenn es die Datei nicht gibt; fertig(null, true), wenn sie da, aber unlesbar ist. Mit "stueck" kommt der Text in Teilen dorthin.
    function lade(name, fertig, stueck) {
        frage(3, name, fertig, stueck);
    }

    function frage(typ, name, fertig, stueck, inhalt) {
        const w = wartende[name];
        if (w) {
            w.fertig.push(w.stueck || stueck ? () => frage(typ, name, fertig, stueck, inhalt) : fertig);
            return;
        }
        wartende[name] = { teile: [], stueck: stueck, fertig: [fertig] };
        kanal.sendMessage(typ, inhalt || name);
    }

    function empfangeTeil(inhalt) {
        const a = inhalt.indexOf("\n"), b = inhalt.indexOf("\n", a + 1), c = inhalt.indexOf("\n", b + 1);
        const name = inhalt.slice(0, a);
        const teil = Number(inhalt.slice(a + 1, b)), von = Number(inhalt.slice(b + 1, c));
        const w = wartende[name];
        if (!w) return;
        if (von > 0) {
            const text = inhalt.slice(c + 1);
            if (w.stueck) w.stueck(text);
            w.teile.push(w.stueck ? "" : text);
            if (teil < von - 1) return;
        }
        delete wartende[name];
        const ganz = von > 0 ? w.teile.join("") : null, unlesbar = von === 0 && inhalt.length > c + 1;
        w.fertig.forEach(f => f(ganz, unlesbar));
    }

    // Höchstens 8000 Zeichen je Teil, Zeichenpaare bleiben zusammen
    function zerlege(text) {
        const teile = [];
        let i = 0;
        do {
            let e = Math.min(i + 8000, text.length);
            const z = text.charCodeAt(e - 1);
            if (e < text.length && z >= 0xD800 && z < 0xDC00) e--;
            teile.push(text.slice(i, e));
            i = e;
        } while (i < text.length);
        return teile;
    }

    function speichere(name, text) {
        sendeInTeilen(2, name, text);
    }

    function sendeInTeilen(typ, name, text) {
        const teile = zerlege(text);
        teile.forEach((t, i) => kanal.sendMessage(typ, name + "\n" + i + "\n" + teile.length + "\n" + t));
    }

    function haengeAn(name, text) {
        zerlege(text).forEach(t => kanal.sendMessage(4, name + "\n" + t));
    }

    // Objekt der Fassung 1 oder null
    function liesObjekt(text) {
        try {
            const o = JSON.parse(text);
            return o && o.fassung === 1 ? o : null;
        } catch (fehler) {
            return null;
        }
    }

    // ---------- Stand: Einstellungen, Wertung, Karten, Themen, Lektionen ----------

    function neuerStand() {
        return {
            fassung: 1,
            wahl: { stufe: 1, farbe: "w", ruecknahme: false, drehen: false, minuten: 0, bonus: 0 },
            wertung: null,      // {wert, zahl}; null, solange keine Anfangswertung gewählt ist
            karten: [],         // {id, stufe, faellig, fen, …}
            themen: {},         // name -> {richtig, falsch, letzte}
            lektionen: {},      // id -> {schritt, fertig}
            gesehen: [],        // zuletzt gesehene Aufgaben, höchstens 500
            sicherung: null,    // {zeit} der letzten Sicherung in die Cloud
            ordner: false       // der Ordner für Sicherungen war schon einmal da
        };
    }

    // Übernimmt nur, was die richtige Form hat
    function gueltigerStand(o) {
        const s = neuerStand();
        if (!o) return s;
        const zahl = Number.isFinite;
        const objekt = x => x !== null && typeof x === "object" && !Array.isArray(x);
        const auswahl = (von, passt) => {
            const nach = {};
            if (objekt(von)) Object.keys(von).forEach(k => { if (objekt(von[k]) && passt(von[k])) nach[k] = von[k]; });
            return nach;
        };
        if (objekt(o.wahl) && gueltigeWahl(o.wahl)) s.wahl = o.wahl;
        if (objekt(o.wertung) && zahl(o.wertung.wert) && zahl(o.wertung.zahl)) s.wertung = o.wertung;
        if (Array.isArray(o.karten))
            s.karten = o.karten.filter(k => objekt(k) && typeof k.id === "string" && Number.isInteger(k.stufe)
                && k.stufe >= 0 && k.stufe < 6 && zahl(k.faellig) && typeof k.fen === "string"
                && ((texte(k.zuege) && k.zuege.length > 1) || (texte(k.gut) && k.gut.length > 0)));
        s.themen = auswahl(o.themen, t => zahl(t.richtig) && zahl(t.falsch) && typeof t.letzte === "string");
        s.lektionen = auswahl(o.lektionen, l => Number.isInteger(l.schritt) && l.schritt >= 0);
        if (texte(o.gesehen)) s.gesehen = o.gesehen;
        if (objekt(o.sicherung) && zahl(o.sicherung.zeit)) s.sicherung = o.sicherung;
        s.ordner = o.ordner === true;
        return s;
    }

    function texte(liste) {
        return Array.isArray(liste) && liste.every(t => typeof t === "string");
    }

    function gueltigeWahl(w) {
        return Number.isInteger(w.stufe) && w.stufe >= 0 && w.stufe <= 12
            && ["w", "b", "zufall"].indexOf(w.farbe) >= 0 && typeof w.ruecknahme === "boolean"
            && Uhr.MINUTEN.indexOf(w.minuten || 0) >= 0 && Uhr.BONUS.indexOf(w.bonus || 0) >= 0;
    }

    function aendere(teil) {
        stand = Object.assign({}, stand, teil);
        speichere("stand", JSON.stringify(stand));
    }

    // Alles Gelernte auf null; Partien, Spielwahl und das Datum der Sicherung bleiben.
    function setzeLernstandZurueck() {
        aendere(Object.assign(neuerStand(), { wahl: stand.wahl, sicherung: stand.sicherung, ordner: stand.ordner }));
    }

    function setzeAnfangswertung(wert) {
        aendere({ wertung: Lernen.neueWertung(wert) });
    }

    // Erster Versuch einer Aufgabe {id, fen, zuege, wertung, themen}. Falsch: legt eine Wiederholungskarte an.
    // Liefert die Änderung der Wertung.
    function werteAufgabe(aufgabe, richtig) {
        const alt = stand.wertung || Lernen.neueWertung();
        const neu = Lernen.werteAufgabe(alt, aufgabe.wertung, richtig);
        aendere({
            wertung: neu,
            themen: Lernen.themaBeantwortet(stand.themen, aufgabe.themen, richtig),
            gesehen: stand.gesehen.filter(id => id !== aufgabe.id).concat([aufgabe.id]).slice(-500),
            karten: richtig ? stand.karten : mitKarten([aufgabe])
        });
        return neu.wert - alt.wert;
    }

    // Vorhandene Karten bleiben, wie sie sind
    function mitKarten(liste) {
        const bekannt = {};
        stand.karten.forEach(k => bekannt[k.id] = true);
        return stand.karten.concat(liste.filter(k => !bekannt[k.id])
            .map(k => Object.assign({}, k, Lernen.neueKarte(k.id, Date.now()))));
    }

    // Je Karte mindestens {id, fen} und "zuege" oder "gut"
    function neueKarten(liste) {
        aendere({ karten: mitKarten(liste) });
    }

    function faelligeKarten() {
        return Lernen.faellige(stand.karten, Date.now());
    }

    function entferneKarte(id) {
        aendere({ karten: stand.karten.filter(k => k.id !== id) });
    }

    // Gelernte Karten fallen weg
    function wiederhole(id, richtig) {
        aendere({
            karten: stand.karten.map(k => k.id === id ? Lernen.beantwortet(k, richtig, Date.now()) : k).filter(k => !k.gelernt)
        });
    }

    function lektion(id) {
        return stand.lektionen[id] || { schritt: 0, fertig: false };
    }

    // Einmal erledigt bleibt erledigt
    function setzeLektion(id, schritt, fertig) {
        const neu = {};
        neu[id] = { schritt: schritt, fertig: !!fertig || lektion(id).fertig };
        aendere({ lektionen: Object.assign({}, stand.lektionen, neu) });
    }

    // ---------- Lektionen und Aufgaben: erst laden, wenn gebraucht ----------

    function lektionen() {
        if (lektionenGeladen === null) {
            try {
                lektionenGeladen = Qt.createQmlObject("import QtQml\nimport \"../daten/lektionen.js\" as L\n"
                    + "QtObject { readonly property var alle: L.LEKTIONEN }", zustand, "Lektionen.qml").alle;
            } catch (fehler) {
                lektionenGeladen = [];
            }
        }
        return lektionenGeladen;
    }

    function naechsteLektion() {
        const offen = lektionen().filter(l => !lektion(l.id).fertig);
        return offen.length ? offen[0] : null;
    }

    // Datei der App, Pfad ab app/daten; fertig(text), leer wenn es sie nicht gibt
    function ladeDaten(pfad, fertig) {
        const ruf = nurDieseSeite(fertig);
        const anfrage = new XMLHttpRequest();
        anfrage.onreadystatechange = () => {
            if (anfrage.readyState === XMLHttpRequest.DONE) ruf(anfrage.responseText);
        };
        anfrage.open("GET", Qt.resolvedUrl("../daten/" + pfad));
        anfrage.send();
    }

    // band 400–2600 in Hundertern; fertig([{id, fen, zuege: [uci], wertung, themen: [name]}])
    function ladeAufgaben(band, fertig) {
        if (aufgabenGeladen.band === band) {
            fertig(aufgabenGeladen.liste);
            return;
        }
        ladeDaten("aufgaben/" + band + ".txt", text => {
            const liste = text.split("\n").filter(z => z !== "").map(z => {
                const f = z.split(";");
                return { id: f[0], fen: f[1], zuege: f[2].split(" "), wertung: Number(f[3]), themen: f[4].split(" ") };
            });
            aufgabenGeladen = { band: band, liste: liste };
            fertig(liste);
        });
    }

    // Lädt die Bänder nacheinander, bis "genug" Aufgaben passen; fertig(liste der passenden)
    function sammleAufgaben(baender, passt, genug, fertig) {
        let liste = [];
        const weiter = i => {
            if (i >= baender.length || liste.length >= genug) fertig(liste);
            else ladeAufgaben(baender[i], band => {
                liste = liste.concat(band.filter(passt));
                weiter(i + 1);
            });
        };
        weiter(0);
    }

    // ---------- Partien ----------

    // Nur die Form; die Züge prüft, wer sie nachspielt.
    function gueltigePartie(p) {
        const gut = p && Number.isInteger(p.nr) && Number.isInteger(p.stufe) && p.stufe >= 0 && p.stufe <= 12
            && (p.farbe === "w" || p.farbe === "b") && Regeln.ausFen(p.startFen) && texte(p.zuege)
            && typeof p.ruecknahme === "boolean" && typeof p.ergebnis === "string" && typeof p.grund === "string"
            && Uhr.gueltig(p.uhr);
        return gut ? p : null;
    }

    // wahl: {stufe, farbe: "w"|"b"|"zufall", ruecknahme, drehen, minuten, bonus}. Stufe 0 = zu zweit an einem Gerät.
    // Läuft auf demselben Brett noch eine, wandert sie als abgebrochen ins Archiv.
    function neuePartie(wahl) {
        brett = brettVon(wahl);
        if (laeuft && partie.zuege.length > 1) beendePartie("*", "abgebrochen");
        aendere({ wahl: wahl });
        const sekunde = Math.floor(Date.now() / 1000);
        setzePartie({
            fassung: 1,
            // Zugleich der Beginn; die letzte vergebene liegt immer noch auf einem der Bretter
            nr: Math.max(sekunde, bretter.partie ? bretter.partie.nr + 1 : 0, bretter.zuzweit ? bretter.zuzweit.nr + 1 : 0),
            stufe: wahl.stufe,
            farbe: !wahl.stufe ? "w" : wahl.farbe !== "zufall" ? wahl.farbe : Math.random() < 0.5 ? "w" : "b",
            ruecknahme: wahl.ruecknahme && !wahl.minuten,
            uhr: Uhr.neu(wahl.minuten, wahl.bonus),         // null = ohne
            drehen: !wahl.stufe && wahl.drehen === true,    // zu zweit: wer am Zug ist, sitzt unten
            startFen: Regeln.START,
            zuege: [],
            ergebnis: "",   // "1-0", "0-1", "1/2-1/2", "*"
            grund: ""
        });
    }

    function brettVon(p) {
        return p.stufe ? "partie" : "zuzweit";
    }

    function setzePartie(p) {
        const neu = Object.assign({}, bretter);
        neu[brett] = p;
        bretter = neu;
        speichere(brett, JSON.stringify(p));
    }

    function setzeZuege(zuege) {
        setzePartie(Object.assign({}, partie, { zuege: zuege }));
    }

    function setzeZugUndUhr(zuege, uhr) {
        setzePartie(Object.assign({}, partie, { zuege: zuege, uhr: uhr }));
    }

    // Erst ins Archiv, dann als beendet merken: so geht nichts verloren, Doppeltes fällt beim Laden weg.
    function beendePartie(ergebnis, grund) {
        if (!laeuft) return;
        const p = Object.assign({}, partie, { ergebnis: ergebnis, grund: grund });
        const engine = "Stockfish 19, Stufe " + p.stufe;
        const namen = !p.stufe ? ["Weiß", "Schwarz"] : p.farbe === "w" ? ["Ich", engine] : [engine, "Ich"];
        haengeAn("partien", JSON.stringify(p) + "\n");
        haengeAn("pgn", Notation.pgn({
            startFen: p.startFen, zuege: p.zuege, ergebnis: ergebnis,
            datum: Qt.formatDate(new Date(p.nr * 1000), "yyyy.MM.dd"),
            weiss: namen[0], schwarz: namen[1]
        }) + "\n");
        if (archiv) archiv = archiv.filter(a => a.nr !== p.nr).concat([p]).sort((a, b) => a.nr - b.nr);    // wie beim Laden
        setzePartie(p);
    }

    // fertig(liste), neueste zuerst
    function ladePartien(fertig) {
        if (archiv) {
            fertig(archiv.slice().reverse());
            return;
        }
        if (archivRufe) {
            archivRufe.push(nurDieseSeite(fertig));
            return;
        }
        archivRufe = [nurDieseSeite(fertig)];
        const nachNr = {};
        let rest = "";
        const nimm = zeile => {
            const p = zeile && gueltigePartie(liesObjekt(zeile));
            if (p) nachNr[p.nr] = p;
        };
        lade("partien", () => {
            nimm(rest);
            archiv = Object.keys(nachNr).map(nr => nachNr[nr]).sort((a, b) => a.nr - b.nr);
            const rufe = archivRufe;
            archivRufe = null;
            rufe.forEach(f => f(archiv.slice().reverse()));
        }, text => {
            const zeilen = (rest + text).split("\n");
            rest = zeilen.pop();
            zeilen.forEach(nimm);
        });
    }

    function gegnerText(p) {
        return p.stufe ? "Stufe " + p.stufe : "Zu zweit";
    }

    // "Gewonnen", "Verloren", "Remis" oder "Abgebrochen", aus Sicht des Spielers; zu zweit "Weiß gewinnt"
    function ergebnisText(p) {
        if (p.ergebnis === "*") return "Abgebrochen";
        if (p.ergebnis === "1/2-1/2") return "Remis";
        if (!p.stufe) return p.ergebnis === "1-0" ? "Weiß gewinnt" : "Schwarz gewinnt";
        return (p.ergebnis === "1-0") === (p.farbe === "w") ? "Gewonnen" : "Verloren";
    }

    function grundText(p) {
        return {
            matt: "Matt", patt: "Patt", tot: "Kein Matt möglich", fuenffach: "Fünffache Wiederholung", "75zuege": "75-Züge-Regel",
            dreifach: "Dreifache Wiederholung", "50zuege": "50-Züge-Regel", aufgabe: "Aufgabe",
            vereinbart: "Vereinbart", zeit: "Zeit"
        }[p.grund] || "";
    }

    // ---------- Sicherung in die reMarkable-Cloud ----------
    // Die Cloud gleicht nur Dokumente ab: der Stand geht als PDF durch den Import der Tablet-Oberfläche.

    property bool sichert: false
    property int sicherungSchritt: 0        // 1 = PDF abgeschickt, 2 = Ordner gesucht, 3 = Import läuft; Verspätetes von der vorigen zählt nicht
    property bool sicherungFehlt: false     // die letzte ist gescheitert
    property double sicherungZeit: 0
    property var dokumente: null            // Zugang zu den Dokumenten der Tablet-Oberfläche
    property var neuerOrdner: ({ id: "", zeit: 0 })     // eben angelegt, vielleicht noch nicht auf der Platte zu finden

    // Von selbst erst, wenn es einmal von Hand geklappt hat, danach höchstens alle 14 Tage.
    Timer {
        id: sicherungFaellig
        interval: 3000
        onTriggered: if (Math.abs(Date.now() - zustand.stand.sicherung.zeit) > 14 * 86400000) zustand.sichere()
    }

    Timer {
        id: sicherungFrist
        interval: 30000
        onTriggered: zustand.sicherungFertig(false)
    }

    function sichere() {
        if (sichert) return;
        sichert = true;
        sicherungFrist.restart();
        sicherungZeit = Date.now();
        const zeit = sicherungZeit, inhalte = { stand: JSON.stringify(stand) }, namen = ["partie", "zuzweit", "partien", "pgn"];
        const weiter = () => {
            const name = namen.shift();
            if (!sichert || zeit !== sicherungZeit) return;
            if (name) {
                lade(name, (text, unlesbar) => {
                    inhalte[name] = text;
                    if (!unlesbar) weiter();
                    else if (zeit === sicherungZeit) sicherungFertig(false);    // nie eine ohne Partien, sie gälte als neueste
                });
            } else {
                sicherungSchritt = 1;
                sendeInTeilen(5, Sicherung.tag(zeit), Sicherung.pdf(inhalte, zeit));
            }
        };
        weiter();
    }

    function sicherungFertig(gut) {
        if (!sichert) return;
        beendeSicherung();
        sicherungFehlt = !gut;
        if (gut) aendere({ sicherung: { zeit: sicherungZeit } });
    }

    function beendeSicherung() {
        sicherungFrist.stop();
        sichert = false;
        sicherungSchritt = 0;
    }

    // Das Modul der Tablet-Oberfläche ist nicht zugesichert: fehlt es, scheitert nur die Sicherung.
    function fuehreEin(pfad) {
        sicherungSchritt = 2;
        if (pfad === "fehler") {
            sicherungFertig(false);
            return;
        }
        const zeit = sicherungZeit;
        mitOrdner(ordner => {
            if (sicherungSchritt !== 2 || zeit !== sicherungZeit) return;
            try {
                verbindeDokumente();
                sicherungSchritt = 3;
                dokumente.hole(Qt.resolvedUrl("file://" + pfad.split("/").map(encodeURIComponent).join("/")), ordner);
            } catch (fehler) {
                sicherungFertig(false);
            }
        });
    }

    function verbindeDokumente() {
        if (dokumente) return;
        dokumente = Qt.createQmlObject("import QtQml\nimport xofm.libs.library\nQtObject {\n"
            + "property var melde\n"
            + "function hole(url, ordner) { DocumentImporter.importFromUrls([url], ordner) }\n"
            + "function lege(name) { return LibraryController.createCollection(\"\", name) }\n"
            + "property var ohr: Connections {\n target: DocumentImporter\n ignoreUnknownSignals: true\n"
            + " function onImported(dokument, ordner, url) { melde(true, url) }\n"
            + " function onFailed() { melde(false) }\n}\n}", zustand, "Dokumente.qml");
        // Auch fremde Importe melden sich hier
        dokumente.melde = (gut, url) => {
            if (sicherungSchritt === 3 && (!gut || url === undefined || String(url).indexOf("Schach-Sicherung-") >= 0)) sicherungFertig(gut);
        };
    }

    // fertig(Kennung) mit dem Ordner „reMattable“ unter den Dokumenten; fehlt er, entsteht er. Geht das nicht: fertig(""), also ganz oben.
    // Von selbst nur beim ersten Start, danach erst wieder mit einer Sicherung – sonst käme ein gelöschter Ordner immer zurück.
    function mitOrdner(fertig) {
        frage(7, "ordner", text => {
            if (text) neuerOrdner = { id: "", zeit: 0 };
            let ordner = text || (Math.abs(Date.now() - neuerOrdner.zeit) < 60000 ? neuerOrdner.id : "");
            try {
                if (!ordner) {
                    verbindeDokumente();
                    ordner = dokumente.lege("reMattable") || "";
                    neuerOrdner = { id: ordner, zeit: Date.now() };
                }
            } catch (fehler) {
                ordner = "";
            }
            if (ordner && !stand.ordner) aendere({ ordner: true });
            fertig(ordner);
        });
    }

    // Neueste Sicherung unter den Dokumenten des Tablets, mit "vor" die neueste vor dieser Zeit: fertig({zeit, inhalte}) oder fertig(null)
    function sucheSicherung(vor, fertig) {
        const ruf = nurDieseSeite(fertig);
        frage(6, "sicherung", text => ruf(Sicherung.lies(text)), undefined, String(vor));
    }

    // Ersetzt alles, was hier gespeichert ist. Die Zeit der Sicherung kommt zuletzt in den Stand: bricht es vorher ab,
    // sichert die App das Halbe nicht von selbst.
    function stelleWiederHer(sicherung) {
        const inhalte = sicherung.inhalte, ordner = stand.ordner;   // der Ordner gehört zu diesem Gerät, nicht zur Sicherung
        beendeSicherung();      // sie enthielte teils Altes, teils Zurückgeholtes
        stand = gueltigerStand(liesObjekt(inhalte.stand));
        aendere({ sicherung: null, ordner: ordner });
        ["partie", "zuzweit", "partien", "pgn"].forEach(name => speichere(name, inhalte[name] || "\n"));
        archiv = null;
        bretter = { partie: gueltigePartie(liesObjekt(inhalte.partie)), zuzweit: gueltigePartie(liesObjekt(inhalte.zuzweit)) };
        aendere({ sicherung: { zeit: sicherung.zeit } });
    }

    // ---------- Auswertungen ----------

    // "daten" ist ein beliebiges Objekt; fertig(daten) oder fertig(null)
    function speichereAuswertung(nr, daten) {
        speichere("auswertung-" + nr, JSON.stringify(Object.assign({}, daten, { fassung: 1 })));
    }

    function ladeAuswertung(nr, fertig) {
        const ruf = nurDieseSeite(fertig);
        lade("auswertung-" + nr, text => ruf(liesObjekt(text)));
    }
}
