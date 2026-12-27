.pragma library
.import "regeln.js" as Regeln
.import "bewertung.js" as Bewertung

// Stufen 1–5: Suche über alle Züge, dann Auswahl mit Fehlern (Verlust = Punkte Gewinnaussicht, 0–100).
//   knoten     Größe der Suche. Unter etwa 6000 fehlen Bewertungen gerade für die schwachen Züge, aus denen die
//              Fehler kommen; die Stufe wird dadurch stärker statt schwächer.
//   maxVerlust schlechtere Züge kommen nie vor
//   fehler     Anteil der Züge, in denen bewusst danebengegriffen wird
//   streuung   wie gern sonst ein etwas schwächerer Zug genommen wird
//   matt1      Wahrscheinlichkeit, ein einzügiges Matt zu sehen
//   dame       Wahrscheinlichkeit, dass ein Zug, der die Dame einstellt, überhaupt in Frage kommt
// Stufen 6–11: Stockfish wählt den schwächeren Zug spätestens bei Tiefe 8, mehr Rechnen ändert nichts und kostet nur Akku.
// Nach Testpartien eingestellt (werkzeuge/stufen_turnier.js): je 40–80 Partien, jede Stufe holt 64–84 % gegen die darunter.
var STUFEN = [
    { knoten: 6000,  maxVerlust: 72, fehler: 0.55, streuung: 14,  matt1: 0.35, dame: 0.35 },
    { knoten: 8000,  maxVerlust: 62, fehler: 0.44, streuung: 11,  matt1: 0.48, dame: 0.12 },
    { knoten: 14000, maxVerlust: 51, fehler: 0.36, streuung: 8.5, matt1: 0.65, dame: 0.015 },
    { knoten: 20000, maxVerlust: 43, fehler: 0.3,  streuung: 6.9, matt1: 0.77, dame: 0.007 },
    { knoten: 24000, maxVerlust: 37, fehler: 0.24, streuung: 5.6, matt1: 0.87, dame: 0.004 },
    { elo: 1320, tiefe: 10, zeit: 1000 },
    { elo: 1500, tiefe: 10, zeit: 1000 },
    { elo: 1700, tiefe: 10, zeit: 1000 },
    { elo: 1900, tiefe: 10, zeit: 1000 },
    { elo: 2200, tiefe: 10, zeit: 1000 },
    { elo: 2600, tiefe: 10, zeit: 1000 },
    { zeit: 2000 }
];

var FEHLER_AB = 8; // ab diesem Verlust ist ein Zug ein Fehlgriff
var WERT = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };

// Wie naheliegend ein Zug für einen Menschen ist
function anziehung(s, zug) {
    let g = 1;
    if (zug.schlag) g *= 3;
    if (Regeln.imSchach(Regeln.ziehe(s, zug))) g *= 2;
    if (zug.art === "kurz" || zug.art === "lang") return g * 2;
    const x = zug.nach % 8, y = zug.nach >> 3;
    if (x >= 2 && x <= 5 && y >= 2 && y <= 5) g *= 1.3;
    if (zug.figur.toLowerCase() === "k") {
        if (s.brett.indexOf("q") >= 0 || s.brett.indexOf("Q") >= 0) g *= 0.3;
    } else if (!zug.schlag && (s.amZug === "w" ? y < (zug.von >> 3) : y > (zug.von >> 3))) {
        g *= 0.7; // Rückzüge werden leicht übersehen
    }
    return g;
}

// Ob der Gegner nach "zug" die Dame ohne nennenswerten Gegenwert schlagen kann
function dameHaengt(s, zug) {
    const danach = Regeln.ziehe(s, zug);
    const dame = s.amZug === "w" ? "Q" : "q";
    const zuege = Regeln.legaleZuege(danach);
    return zuege.some(z => {
        if (z.schlag !== dame) return false;
        const zurueck = Regeln.legaleZuege(Regeln.ziehe(danach, z)).some(r => r.nach === z.nach);
        const gegenwert = (zug.schlag ? WERT[zug.schlag.toLowerCase()] : 0) + (zurueck ? WERT[z.figur.toLowerCase()] : 0);
        return gegenwert < 8;
    });
}

function los(liste, gewicht, zufall) {
    const gewichte = liste.map(gewicht);
    let rest = zufall() * gewichte.reduce((a, b) => a + b, 0);
    for (let i = 0; i < liste.length; i++) {
        rest -= gewichte[i];
        if (rest < 0) return liste[i];
    }
    return liste[liste.length - 1];
}

// linien: [{bew, zuege}] wie von der Maschine (Sicht von Weiß), stufe 1–5, stellung: vor dem Zug.
// Liefert den gewählten Zug als UCI-Text oder null.
function waehle(linien, stufe, zufall, stellung) {
    const p = STUFEN[stufe - 1];
    const w = stellung.amZug === "w";
    const alle = [];
    for (let i = 0; i < linien.length; i++) {
        const zug = Regeln.ausUci(stellung, linien[i].zuege[0]);
        if (!zug) continue;
        const bew = linien[i].bew;
        const matt = Bewertung.mattFuer(bew, stellung.amZug);
        alle.push({
            text: linien[i].zuege[0],
            zug: zug,
            gewinn: w ? Bewertung.gewinn(bew) : 100 - Bewertung.gewinn(bew),
            cp: matt ? matt * 10000 : (w ? bew.cp : -bew.cp),
            matt1: matt === 1 && Math.abs(bew.matt) === 1
        });
    }
    if (!alle.length) return null;

    let rest = alle;
    const matts = alle.filter(a => a.matt1);
    if (matts.length) {
        if (zufall() < p.matt1) return matts[0].text;
        const ohne = alle.filter(a => !a.matt1);
        if (ohne.length) rest = ohne;
    }

    const besterGewinn = Math.max.apply(null, rest.map(a => a.gewinn));
    const besterCp = Math.max.apply(null, rest.map(a => a.cp));
    rest.forEach(a => a.verlust = besterGewinn - a.gewinn);
    let kandidaten = rest.filter(a => a.verlust <= p.maxVerlust);

    // cp statt Gewinnaussicht: auf gewonnener Stellung fiele das Einstellen der Dame sonst nicht auf
    if (zufall() >= p.dame) {
        const sicher = kandidaten.filter(a => besterCp - a.cp < 300 || !dameHaengt(stellung, a.zug));
        if (sicher.length) kandidaten = sicher;
    }

    const gut = kandidaten.filter(a => a.verlust <= FEHLER_AB);
    const daneben = kandidaten.filter(a => a.verlust > FEHLER_AB);
    const fehlgriff = daneben.length > 0 && (zufall() < p.fehler || !gut.length);
    const auswahl = fehlgriff ? daneben : gut.length ? gut : kandidaten;
    // Beim Fehlgriff zählt der Verlust nur schwach: was naheliegt, wird gespielt
    const breite = fehlgriff ? p.streuung * 3 : p.streuung;
    const kleinster = Math.min.apply(null, auswahl.map(a => a.verlust));
    return los(auswahl, a => anziehung(stellung, a.zug) * Math.exp(-(a.verlust - kleinster) / breite), zufall).text;
}
