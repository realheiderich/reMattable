.pragma library
.import "regeln.js" as Regeln
.import "bewertung.js" as Bewertung

// Macht aus den Bewertungen aller Stellungen einer Partie Urteile, Genauigkeit und Übungskarten.
// Ein "Eintrag" ist die knappe, speicherbare Bewertung einer Stellung:
// [wert, "beste Linie in UCI", [[zug, wert], …weitere gute Züge]]
// "wert": Zahl = Centibauern, "m3"/"m-3" = Matt in 3, "w"/"b" = mattgesetzt, Sieger. Immer aus Sicht von Weiß.

var LINIE = 8;          // Halbzüge der besten Linie
var SPIELRAUM = 5;      // Prozentpunkte, die eine richtige Antwort schlechter sein darf
var ZEICHEN = { ungenau: "?!", fehler: "?", patzer: "??" };
var NAMEN = { ungenau: "Ungenau", fehler: "Fehler", patzer: "Patzer" };

function wert(bew) {
    if (bew.matt === null || bew.matt === undefined) return bew.cp;
    return bew.matt === 0 ? bew.sieger : "m" + bew.matt;
}

function bewertung(w) {
    if (typeof w === "number") return { cp: w, matt: null };
    if (w === "w" || w === "b") return { cp: null, matt: 0, sieger: w };
    return { cp: null, matt: Number(w.slice(1)) };
}

// Aus der Antwort der Maschine: {linien: [{bew, zuege}]}
function eintrag(ergebnis) {
    const erste = ergebnis.linien[0];
    return [wert(erste.bew), erste.zuege.slice(0, LINIE).join(" "),
        ergebnis.linien.slice(1).filter(l => l.zuege.length).map(l => [l.zuege[0], wert(l.bew)])];
}

function gueltigerWert(w) {
    return Number.isFinite(w) || (typeof w === "string" && /^(w|b|m-?[1-9][0-9]*)$/.test(w));
}

function gueltigerEintrag(e) {
    return Array.isArray(e) && gueltigerWert(e[0]) && typeof e[1] === "string" && Array.isArray(e[2])
        && e[2].every(a => Array.isArray(a) && typeof a[0] === "string" && gueltigerWert(a[1]));
}

// Die brauchbaren Einträge eines gespeicherten Zwischenstands {zuege: "…", stellungen: []}
function gespeichert(daten, zuege) {
    if (!daten || daten.zuege !== zuege.join(" ") || !Array.isArray(daten.stellungen)) return [];
    const liste = daten.stellungen.slice(0, zuege.length + 1);
    let n = 0;
    while (n < liste.length && gueltigerEintrag(liste[n])) n++;
    return liste.slice(0, n);
}

function besterZug(e) {
    return e[1].split(" ")[0];
}

// Alles über die ganze Partie; "eintraege" hat einen je Stellung (zuege.length + 1).
// "fehler" nennt die beanstandeten Züge, "halbzug" zählt ab 1.
function bericht(zuege, stellungen, eintraege) {
    const bews = eintraege.map(e => bewertung(e[0]));
    const urteile = [], fehler = [];
    const leer = () => ({ patzer: 0, fehler: 0, ungenau: 0 });
    const anzahl = { w: leer(), b: leer() };
    for (let i = 0; i < zuege.length; i++) {
        const farbe = stellungen[i].amZug;
        const u = Bewertung.urteil(bews[i], bews[i + 1], farbe, zuege[i] === besterZug(eintraege[i]));
        urteile.push(u);
        if (!u) continue;
        anzahl[farbe][u]++;
        fehler.push({ halbzug: i + 1, farbe: farbe, urteil: u });
    }
    const beginnt = stellungen[0].amZug;
    return {
        urteile: urteile,
        fehler: fehler,
        anzahl: anzahl,
        genauigkeit: {
            w: Bewertung.partieGenauigkeit(bews, "w", beginnt),
            b: Bewertung.partieGenauigkeit(bews, "b", beginnt)
        }
    };
}

// Höchstens SPIELRAUM schlechter; "beste" und "bew" sind Bewertungen
function gutGenug(beste, bew, farbe) {
    const verlust = Bewertung.gewinn(beste) - Bewertung.gewinn(bew);
    return (farbe === "w" ? verlust : -verlust) <= SPIELRAUM;
}

// Gute Züge aus den berechneten Linien; der beste zuerst, der gespielte Fehler nie
function guteZuege(e, farbe, gespielt) {
    return [besterZug(e)].concat(e[2].filter(a => gutGenug(bewertung(e[0]), bewertung(a[1]), farbe)).map(a => a[0]))
        .filter(z => z !== "" && z !== gespielt);
}

// Ob ein Zug, der nicht in "gut" steht, auch richtig ist: dort stehen nur die besten drei.
// "bew" ist die Bewertung der Stellung nach dem Zug.
function auchGut(karte, uci, bew) {
    return uci !== karte.gespielt && gutGenug(bewertung(karte.wert), bew, karte.fen.split(" ")[1]);
}

// Wiederholungskarten für die eigenen Fehler und Patzer; zu zweit (Stufe 0) für die beider Seiten
function karten(partie, stellungen, eintraege, b) {
    return b.fehler.filter(f => (partie.stufe === 0 || f.farbe === partie.farbe) && f.urteil !== "ungenau").map(f => {
        const i = f.halbzug - 1;
        return {
            id: "p" + partie.nr + "-" + f.halbzug,
            fen: Regeln.zuFen(stellungen[i]),
            gut: guteZuege(eintraege[i], f.farbe, partie.zuege[i]),
            wert: eintraege[i][0],
            gespielt: partie.zuege[i],
            linie: eintraege[i][1].split(" "),
            letzter: i ? partie.zuege[i - 1] : ""
        };
    }).filter(k => k.gut.length);
}

// "text": eroeffnungen.txt mit Zeilen "schluessel;eco;name". Die letzte bekannte Stellung zählt.
function eroeffnung(text, stellungen) {
    const stelle = {};
    // So weit reicht keine Eröffnung der Liste
    for (let i = 0; i < Math.min(stellungen.length, 50); i++) stelle[Regeln.schluessel(stellungen[i])] = i + 1;
    let beste = 0, treffer = null;
    text.split("\n").forEach(zeile => {
        const f = zeile.split(";");
        if (stelle[f[0]] > beste) {
            beste = stelle[f[0]];
            treffer = { eco: f[1], name: f[2] };
        }
    });
    return treffer;
}

// Kurz wie im Schachbuch: "+1,3", "-0,4", "#3", "#-3", "1-0"
function bewertungText(w) {
    if (w === "w") return "1-0";
    if (w === "b") return "0-1";
    if (typeof w === "string") return "#" + w.slice(1);
    const text = (w / 100).toFixed(1).replace(".", ",");
    return text === "-0,0" ? "0,0" : (w > 0 && text !== "0,0" ? "+" : "") + text;
}
