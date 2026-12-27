.pragma library
.import "regeln.js" as Regeln

var BUCHSTABEN = {
    de: { k: "K", q: "D", r: "T", b: "L", n: "S" },
    en: { k: "K", q: "Q", r: "R", b: "B", n: "N" }
};

// Zug ohne Schach- oder Mattzeichen
function grundform(s, zug, sprache) {
    if (zug.art === "kurz") return "O-O";
    if (zug.art === "lang") return "O-O-O";
    const zeichen = BUCHSTABEN[sprache] || BUCHSTABEN.de;
    const art = zug.figur.toLowerCase();
    const von = Regeln.feldName(zug.von);
    let text = "";
    if (art === "p") {
        if (zug.schlag) text = von[0];
    } else {
        text = zeichen[art];
        // Nur legale Züge zählen: eine gefesselte Figur macht nichts mehrdeutig.
        const andere = Regeln.legaleZuege(s).filter(z => z.figur === zug.figur && z.nach === zug.nach && z.von !== zug.von);
        if (andere.length) {
            if (!andere.some(z => z.von % 8 === zug.von % 8)) text += von[0];
            else if (!andere.some(z => (z.von >> 3) === (zug.von >> 3))) text += von[1];
            else text += von;
        }
    }
    if (zug.schlag) text += "x";
    text += Regeln.feldName(zug.nach);
    if (zug.umw) text += "=" + zeichen[zug.umw];
    return text;
}

function san(s, zug, sprache) {
    const text = grundform(s, zug, sprache);
    const danach = Regeln.ziehe(s, zug);
    if (!Regeln.imSchach(danach)) return text;
    return text + (Regeln.legaleZuege(danach).length ? "+" : "#");
}

// Englische Notation; null, wenn kein oder mehr als ein Zug passt
function ausSan(s, text) {
    if (typeof text !== "string") return null;
    const t = text.trim().replace(/[+#!?]+$/, "").replace(/0/g, "O");
    let passt;
    if (t === "O-O" || t === "O-O-O") {
        const art = t === "O-O" ? "kurz" : "lang";
        passt = z => z.art === art;
    } else {
        const m = /^([KQRBN])?([a-h])?([1-8])?(x)?([a-h][1-8])(?:=?([QRBN]))?$/.exec(t);
        if (!m) return null;
        const art = (m[1] || "p").toLowerCase();
        const nach = Regeln.feldZahl(m[5]);
        const umw = (m[6] || "").toLowerCase();
        passt = z => {
            const von = Regeln.feldName(z.von);
            if (z.figur.toLowerCase() !== art || z.nach !== nach || z.umw !== umw) return false;
            if ((m[2] && von[0] !== m[2]) || (m[3] && von[1] !== m[3])) return false;
            if (m[4] && !z.schlag) return false;
            // "e4" meint nie einen Bauernschlag
            return !(art === "p" && !m[2] && z.schlag);
        };
    }
    const treffer = Regeln.legaleZuege(s).filter(passt);
    return treffer.length === 1 ? treffer[0] : null;
}

// Zugnummern und Züge einzeln; hört beim ersten unmöglichen Zug auf
function teile(s, uciListe, sprache) {
    const liste = [];
    for (let i = 0; i < uciListe.length; i++) {
        const z = Regeln.ausUci(s, uciListe[i]);
        if (!z) break;
        if (s.amZug === "w") liste.push(s.zug + ".");
        else if (i === 0) liste.push(s.zug + "...");
        liste.push(san(s, z, sprache));
        s = Regeln.ziehe(s, z);
    }
    return liste;
}

function linie(s, uciListe, sprache) {
    return teile(s, uciListe, sprache).join(" ");
}

function angabe(name, wert) {
    return "[" + name + " \"" + String(wert).replace(/\\/g, "\\\\").replace(/"/g, "\\\"") + "\"]\n";
}

// datum als "JJJJ.MM.TT" oder "JJJJ-MM-TT"
function pgn(partie) {
    const ergebnis = partie.ergebnis || "*";
    const start = Regeln.ausFen(partie.startFen || Regeln.START);
    let kopf = angabe("Event", "?") + angabe("Site", "?")
        + angabe("Date", partie.datum ? partie.datum.replace(/-/g, ".") : "????.??.??")
        + angabe("Round", "?") + angabe("White", partie.weiss || "?") + angabe("Black", partie.schwarz || "?")
        + angabe("Result", ergebnis);
    const fen = Regeln.zuFen(start);
    if (fen !== Regeln.START) kopf += angabe("SetUp", "1") + angabe("FEN", fen);

    const worte = teile(start, partie.zuege || [], "en").concat([ergebnis]);
    let text = "", zeile = "";
    for (let i = 0; i < worte.length; i++) {
        if (zeile && zeile.length + 1 + worte[i].length >= 80) {
            text += zeile + "\n";
            zeile = "";
        }
        zeile += (zeile ? " " : "") + worte[i];
    }
    return kopf + "\n" + text + zeile + "\n";
}
