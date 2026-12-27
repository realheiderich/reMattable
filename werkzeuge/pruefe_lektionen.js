// Prüft Lektionen: node werkzeuge/pruefe_lektionen.js [datei.js …]
"use strict";
const path = require("path");
const { lade: ladeLogik, ladePfad } = require("../tests/lade.js");
const R = ladeLogik("regeln");

const STANDARD = path.join(__dirname, "..", "app", "daten", "lektionen.js");
const MAX_TEXT = 220;

// Themen der Lichess-Aufgabendatenbank
const THEMEN = new Set((
    "advancedPawn advantage anastasiaMate arabianMate attackingF2F7 attraction backRankMate balestraMate "
    + "bishopEndgame blindSwineMate bodenMate capturingDefender castling clearance collinearMove cornerMate "
    + "crushing defensiveMove deflection discoveredAttack discoveredCheck doubleBishopMate doubleCheck "
    + "dovetailMate enPassant endgame epauletteMate equality exposedKing fork hangingPiece hookMate "
    + "interference intermezzo killBoxMate kingsideAttack knightEndgame long master masterVsMaster mate "
    + "mateIn1 mateIn2 mateIn3 mateIn4 mateIn5 middlegame morphysMate oneMove opening operaMate pawnEndgame "
    + "pillsburysMate pin promotion queenEndgame queenRookEndgame queensideAttack quietMove rookEndgame "
    + "sacrifice short skewer smotheredMate superGM swallowstailMate trappedPiece triangleMate "
    + "underPromotion veryLong vukovicMate xRayAttack zugzwang").split(" "));

// Pflichtfelder und freiwillige Felder je Schrittart (neben "art")
const ARTEN = {
    zeigen: { pflicht: ["text", "fen"], frei: ["zuege", "pfeile", "felder"] },
    zug: { pflicht: ["text", "fen", "linie", "hinweis"], frei: ["matt"] },
    aufgaben: { pflicht: ["text", "thema", "von", "bis", "anzahl"], frei: [] },
    ausspielen: { pflicht: ["text", "fen", "seite", "ziel", "zuege"], frei: [] }
};

function istText(x) {
    return typeof x === "string" && x.trim() !== "";
}

function istPositiv(x) {
    return Number.isInteger(x) && x > 0;
}

// ---- Mattlöser ----

function istMatt(s) {
    return R.imSchach(s) && R.legaleZuege(s).length === 0;
}

// Zuletzt erfolgreiche Verteidigung je Suchtiefe; zuerst probiert, spart den Großteil der Suche
const widerlegung = [];
const gemerkt = new Map(); // Stellung → kürzestes Matt

// Setzt der Zug in höchstens n eigenen Zügen matt?
function zugMattetIn(s, zug, n) {
    const t = R.ziehe(s, zug);
    const schach = R.imSchach(t);
    if (n === 1 && !schach) return false;
    const antworten = R.legaleZuege(t);
    if (antworten.length === 0) return schach;
    if (n === 1) return false;
    const zuerst = antworten.findIndex(a => R.uci(a) === widerlegung[n]);
    if (zuerst > 0) antworten.unshift(antworten.splice(zuerst, 1)[0]);
    return antworten.every(a => {
        if (mattIn(R.ziehe(t, a), n - 1)) return true;
        widerlegung[n] = R.uci(a);
        return false;
    });
}

function mattIn(s, n) {
    return R.legaleZuege(s).some(z => zugMattetIn(s, z, n));
}

// 1, 2, 3 oder 0 (kein Matt in höchstens 3)
function kuerzestesMatt(s) {
    const stellung = R.schluessel(s);
    if (!gemerkt.has(stellung)) gemerkt.set(stellung, [1, 2, 3].find(n => mattIn(s, n)) || 0);
    return gemerkt.get(stellung);
}

function mattZuege(s, n) {
    return R.legaleZuege(s).filter(z => zugMattetIn(s, z, n)).map(R.uci);
}

// "Matt in 2", "Matt in einem Zug", "Matt in drei Zügen" → Zahl, sonst 0
function mattImText(text) {
    const m = /\bmatt\s+in\s+(?:(\d+)|(einem|zwei|drei)\s+z(?:ug|ügen)(?![a-zäöü]))/i.exec(text);
    if (!m) return 0;
    return m[1] ? Number(m[1]) : { einem: 1, zwei: 2, drei: 3 }[m[2].toLowerCase()];
}

// ---- Prüfungen ----

function pruefeFolge(s, zuege, fehler) {
    for (const text of zuege) {
        const z = R.ausUci(s, text);
        if (!z) return fehler("unerlaubter Zug " + text + " in " + R.zuFen(s));
        s = R.ziehe(s, z);
    }
}

// Alle Verzweigungen der Lösung durchspielen. "matt" = im Text verlangte Mattlänge oder 0.
function pruefeLinie(s, schritt, matt, fehler) {
    const linie = schritt.linie;
    function ab(s, i, gespielt) {
        const erlaubt = linie[i];
        if (!Array.isArray(erlaubt) || erlaubt.length === 0 || !erlaubt.every(istText))
            return fehler("linie[" + i + "] muss eine Liste von Zügen sein");

        // Solange die verlangte Mattführung läuft: alle gleich schnellen Züge erlaubt, keine langsameren
        const n = matt >= 1 && matt <= 3 && i / 2 < matt ? kuerzestesMatt(s) : 0;
        if (n && (i > 0 || n === matt)) { // falsche Länge am Anfang meldet pruefeSchritt
            const schnellste = mattZuege(s, n);
            // bei matt:true gilt jedes sofortige Matt ohnehin
            if (!(n === 1 && schritt.matt))
                for (const z of schnellste)
                    if (erlaubt.indexOf(z) < 0)
                        fehler("Zug " + z + " setzt ebenso schnell matt (in " + n + "), fehlt in linie[" + i + "]");
            for (const z of erlaubt)
                if (schnellste.indexOf(z) < 0)
                    fehler("Zug " + z + " in linie[" + i + "] führt nicht zum Matt in " + n);
        }

        for (const text of erlaubt) {
            const zug = R.ausUci(s, text);
            const weg = gespielt.concat(text);
            if (!zug) {
                fehler("unerlaubter Zug " + text + " nach [" + gespielt.join(" ") + "]");
                continue;
            }
            let t = R.ziehe(s, zug);
            if (schritt.matt && istMatt(t)) continue;
            if (i + 1 < linie.length) {
                const antwort = R.ausUci(t, linie[i + 1]);
                if (!antwort) {
                    fehler("unerlaubte Antwort " + linie[i + 1] + " nach [" + weg.join(" ") + "]");
                    continue;
                }
                t = R.ziehe(t, antwort);
                weg.push(linie[i + 1]);
            }
            if (i + 2 < linie.length) ab(t, i + 2, weg);
            else if (schritt.matt && !istMatt(t)) fehler("matt:true, aber kein Matt nach [" + weg.join(" ") + "]");
        }
    }
    ab(s, 0, []);
}

function pruefeSchritt(schritt, fehler) {
    if (!schritt || !Object.prototype.hasOwnProperty.call(ARTEN, schritt.art))
        return fehler("unbekannte art " + JSON.stringify(schritt && schritt.art));
    const art = ARTEN[schritt.art];
    for (const feld of art.pflicht)
        if (schritt[feld] === undefined) return fehler("Feld \"" + feld + "\" fehlt");
    for (const feld of Object.keys(schritt))
        if (feld !== "art" && art.pflicht.indexOf(feld) < 0 && art.frei.indexOf(feld) < 0)
            fehler("unbekanntes Feld \"" + feld + "\"");

    for (const feld of ["text", "hinweis"]) {
        if (schritt[feld] === undefined) continue;
        if (!istText(schritt[feld])) return fehler(feld + " ist leer oder kein Text");
        if (schritt[feld].length > MAX_TEXT) fehler(feld + " hat " + schritt[feld].length + " Zeichen (höchstens " + MAX_TEXT + ")");
    }

    if (schritt.art === "aufgaben") {
        if (!THEMEN.has(schritt.thema)) fehler("unbekanntes Thema \"" + schritt.thema + "\"");
        if (!istPositiv(schritt.von) || !istPositiv(schritt.bis) || schritt.von > schritt.bis) fehler("von/bis ungültig");
        if (!istPositiv(schritt.anzahl)) fehler("anzahl ungültig");
        return;
    }

    const s = R.ausFen(schritt.fen);
    if (!s) return fehler("ungültige FEN " + schritt.fen);

    const matt = mattImText(schritt.text);
    if (matt >= 1 && matt <= 3) {
        const n = kuerzestesMatt(s);
        if (n !== matt)
            fehler("Text sagt Matt in " + matt + ", " + (n ? "es geht in " + n : "es gibt keines in höchstens 3"));
    } else if (matt > 3) {
        console.warn("Hinweis: Matt in " + matt + " wird nicht geprüft: " + schritt.fen);
    }

    if (schritt.art === "zeigen") {
        if (schritt.zuege !== undefined) {
            if (Array.isArray(schritt.zuege)) pruefeFolge(s, schritt.zuege, fehler);
            else fehler("zuege muss eine Liste sein");
        }
        for (const p of schritt.pfeile || [])
            if (!/^([a-h][1-8]){2}$/.test(p) || p.slice(0, 2) === p.slice(2)) fehler("ungültiger Pfeil " + p);
        for (const f of schritt.felder || [])
            if (R.feldZahl(f) < 0) fehler("ungültiges Feld " + f);
    } else if (schritt.art === "zug") {
        if (schritt.matt !== undefined && typeof schritt.matt !== "boolean") fehler("matt muss true oder false sein");
        if (!Array.isArray(schritt.linie) || schritt.linie.length === 0) return fehler("linie fehlt oder ist leer");
        pruefeLinie(s, schritt, matt, fehler);
    } else {
        if (schritt.seite !== "w" && schritt.seite !== "b") fehler("seite muss w oder b sein");
        if (["matt", "umwandlung", "remis"].indexOf(schritt.ziel) < 0) fehler("unbekanntes ziel " + schritt.ziel);
        if (!istPositiv(schritt.zuege)) fehler("zuege muss eine Zahl ab 1 sein");
    }
}

// "ids" sammelt die Kennungen über alle Dateien
function pruefe(lektionen, ids, melde) {
    lektionen.forEach((l, i) => {
        const name = l && istText(l.id) ? l.id : "Lektion " + (i + 1);
        const fehler = grund => melde(name + ": " + grund);
        if (!l || !istText(l.id)) return fehler("id fehlt");
        if (ids.has(l.id)) fehler("id doppelt");
        ids.add(l.id);
        if ([1, 2, 3, 4].indexOf(l.stufe) < 0) fehler("stufe muss 1–4 sein");
        if (!istText(l.titel)) fehler("titel fehlt");
        for (const feld of Object.keys(l))
            if (["id", "stufe", "titel", "schritte"].indexOf(feld) < 0) fehler("unbekanntes Feld \"" + feld + "\"");
        if (!Array.isArray(l.schritte) || l.schritte.length === 0) return fehler("schritte fehlen");
        l.schritte.forEach((schritt, j) =>
            pruefeSchritt(schritt, grund => melde(name + ", Schritt " + (j + 1) + ": " + grund)));
    });
}

// Alle Listen, deren Name mit LEKTIONEN beginnt
function lade(datei) {
    const inhalt = ladePfad(path.resolve(datei));
    const listen = Object.keys(inhalt).filter(k => k.startsWith("LEKTIONEN") && Array.isArray(inhalt[k]));
    if (!listen.length) throw new Error("keine Liste LEKTIONEN… gefunden (mit var anlegen)");
    return listen.map(k => inhalt[k]);
}

function haupt(dateien) {
    const ids = new Set();
    let anzahl = 0, fehler = 0;
    const melde = text => {
        fehler++;
        console.error(text);
    };
    for (const datei of dateien.length ? dateien : [STANDARD]) {
        try {
            for (const liste of lade(datei)) {
                anzahl += liste.length;
                pruefe(liste, ids, melde);
            }
        } catch (e) {
            melde(datei + ": " + e.message);
        }
    }
    console.log(anzahl + " Lektionen geprüft, " + fehler + " Fehler");
    return fehler ? 1 : 0;
}

process.exitCode = haupt(process.argv.slice(2));
