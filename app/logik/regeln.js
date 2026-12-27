.pragma library

// Felder 0–63 (a1 = 0, h8 = 63), Figuren als FEN-Zeichen, leer = "".

var START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

var FARBE = { P: "w", N: "w", B: "w", R: "w", Q: "w", K: "w", p: "b", n: "b", b: "b", r: "b", q: "b", k: "b" };

// Zielfelder je Feld, einmal vorab berechnet
var SPRINGER = spruenge([[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]]);
var KOENIG = spruenge([[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]]);
var BAUERNSCHLAG = { w: spruenge([[-1, 1], [1, 1]]), b: spruenge([[-1, -1], [1, -1]]) };
var GERADE = strahlen([[1, 0], [-1, 0], [0, 1], [0, -1]]);
var SCHRAEG = strahlen([[1, 1], [-1, 1], [1, -1], [-1, -1]]);
var ALLE_RICHTUNGEN = GERADE.map((g, f) => g.concat(SCHRAEG[f]));

// Rochaderechte, die verfallen, wenn ein Zug dieses Feld verlässt oder betritt
var RECHTE = { 0: "Q", 4: "KQ", 7: "K", 56: "q", 60: "kq", 63: "k" };

function strahlen(richtungen) {
    const alle = [];
    for (let f = 0; f < 64; f++) {
        const je = [];
        for (let i = 0; i < richtungen.length; i++) {
            const strahl = [];
            let x = f % 8 + richtungen[i][0], y = (f >> 3) + richtungen[i][1];
            while (x >= 0 && x < 8 && y >= 0 && y < 8) {
                strahl.push(y * 8 + x);
                x += richtungen[i][0];
                y += richtungen[i][1];
            }
            if (strahl.length) je.push(strahl);
        }
        alle.push(je);
    }
    return alle;
}

function spruenge(schritte) {
    return strahlen(schritte).map((je, f) => je.map(s => s[0]));
}

function andere(farbe) {
    return farbe === "w" ? "b" : "w";
}

function feldName(n) {
    return "abcdefgh"[n % 8] + ((n >> 3) + 1);
}

function feldZahl(text) {
    if (!/^[a-h][1-8]$/.test(text)) return -1;
    return "abcdefgh".indexOf(text[0]) + (Number(text[1]) - 1) * 8;
}

// Mehr Bauern und umgewandelte Figuren, als eine Seite haben kann; das Schachprogramm beendet sich dabei
function zuViele(anzahl, figuren) {
    const n = i => anzahl[figuren[i]] || 0;
    return n(0) + Math.max(0, n(1) - 2) + Math.max(0, n(2) - 2) + Math.max(0, n(3) - 2) + Math.max(0, n(4) - 1) > 8;
}

function ausFen(fen) {
    if (typeof fen !== "string") return null;
    const teile = fen.trim().split(/\s+/);
    if (teile.length < 4 || teile.length > 6) return null;
    const reihen = teile[0].split("/");
    if (reihen.length !== 8) return null;
    const brett = [];
    for (let i = 0; i < 64; i++) brett.push("");
    const anzahl = {};
    for (let r = 0; r < 8; r++) {
        const y = 7 - r;
        let x = 0;
        for (let i = 0; i < reihen[r].length; i++) {
            const z = reihen[r][i];
            if (z >= "1" && z <= "8") {
                x += Number(z);
                continue;
            }
            if (!FARBE[z] || x > 7) return null;
            if ((z === "p" || z === "P") && (y === 0 || y === 7)) return null;
            anzahl[z] = (anzahl[z] || 0) + 1;
            brett[y * 8 + x] = z;
            x++;
        }
        if (x !== 8) return null;
    }
    if (anzahl.K !== 1 || anzahl.k !== 1 || zuViele(anzahl, "PNBRQ") || zuViele(anzahl, "pnbrq")) return null;

    const amZug = teile[1];
    if (amZug !== "w" && amZug !== "b") return null;
    const gegner = andere(amZug);
    if (angegriffenAuf(brett, brett.indexOf(gegner === "w" ? "K" : "k"), amZug)) return null;

    if (!/^(-|[KQkq]+)$/.test(teile[2])) return null;
    let rochade = "";
    if (brett[4] === "K" && brett[7] === "R" && teile[2].indexOf("K") >= 0) rochade += "K";
    if (brett[4] === "K" && brett[0] === "R" && teile[2].indexOf("Q") >= 0) rochade += "Q";
    if (brett[60] === "k" && brett[63] === "r" && teile[2].indexOf("k") >= 0) rochade += "k";
    if (brett[60] === "k" && brett[56] === "r" && teile[2].indexOf("q") >= 0) rochade += "q";

    let ep = -1;
    if (teile[3] !== "-") {
        const f = feldZahl(teile[3]);
        if (f < 0) return null;
        // nur behalten, wenn gerade ein Doppelschritt dorthin geführt haben kann
        const vor = amZug === "w" ? -8 : 8;
        if ((f >> 3) === (amZug === "w" ? 5 : 2) && brett[f] === "" && brett[f - vor] === ""
                && brett[f + vor] === (amZug === "w" ? "p" : "P"))
            ep = f;
    }

    const halb = teile.length > 4 ? teile[4] : "0";
    const zug = teile.length > 5 ? teile[5] : "1";
    if (!/^\d{1,4}$/.test(halb) || !/^\d{1,4}$/.test(zug)) return null;

    return { brett: brett, amZug: amZug, rochade: rochade || "-", ep: ep, halb: Number(halb), zug: Math.max(1, Number(zug)) };
}

function figurenText(brett) {
    let text = "";
    for (let y = 7; y >= 0; y--) {
        let leer = 0;
        for (let x = 0; x < 8; x++) {
            const p = brett[y * 8 + x];
            if (p === "") {
                leer++;
                continue;
            }
            if (leer) text += leer;
            leer = 0;
            text += p;
        }
        if (leer) text += leer;
        if (y) text += "/";
    }
    return text;
}

function zuFen(s) {
    return [figurenText(s.brett), s.amZug, s.rochade, s.ep < 0 ? "-" : feldName(s.ep), s.halb, s.zug].join(" ");
}

function koenigsfeld(s, farbe) {
    return s.brett.indexOf(farbe === "w" ? "K" : "k");
}

function stehtEiner(brett, felder, figur) {
    for (let i = 0; i < felder.length; i++)
        if (brett[felder[i]] === figur) return true;
    return false;
}

// Erste Figur eines Strahls ist eine der beiden gesuchten
function trifft(brett, strahlenListe, a, b) {
    for (let i = 0; i < strahlenListe.length; i++) {
        const strahl = strahlenListe[i];
        for (let j = 0; j < strahl.length; j++) {
            const p = brett[strahl[j]];
            if (p === "") continue;
            if (p === a || p === b) return true;
            break;
        }
    }
    return false;
}

function angegriffenAuf(brett, feld, vonFarbe) {
    const w = vonFarbe === "w";
    // Ein Bauer greift "feld" von dort an, wohin ein Bauer der Gegenfarbe von "feld" aus schlüge.
    return stehtEiner(brett, BAUERNSCHLAG[w ? "b" : "w"][feld], w ? "P" : "p")
        || stehtEiner(brett, SPRINGER[feld], w ? "N" : "n")
        || stehtEiner(brett, KOENIG[feld], w ? "K" : "k")
        || trifft(brett, GERADE[feld], w ? "R" : "r", w ? "Q" : "q")
        || trifft(brett, SCHRAEG[feld], w ? "B" : "b", w ? "Q" : "q");
}

function angegriffen(s, feld, vonFarbe) {
    return angegriffenAuf(s.brett, feld, vonFarbe);
}

function imSchach(s) {
    return angegriffenAuf(s.brett, koenigsfeld(s, s.amZug), andere(s.amZug));
}

function neuerZug(von, nach, figur, schlag, umw, art) {
    return { von: von, nach: nach, figur: figur, schlag: schlag, umw: umw, art: art };
}

function bauernzug(liste, von, nach, figur, schlag) {
    if (nach >= 8 && nach < 56) {
        liste.push(neuerZug(von, nach, figur, schlag, "", ""));
        return;
    }
    for (let i = 0; i < 4; i++) liste.push(neuerZug(von, nach, figur, schlag, "qrbn"[i], ""));
}

// Züge der Figur auf "von", ohne zu prüfen, ob der eigene König danach im Schach steht
function erzeuge(s, von, liste) {
    const brett = s.brett;
    const figur = brett[von];
    const eigene = s.amZug;

    if (figur === "P" || figur === "p") {
        const vor = eigene === "w" ? 8 : -8;
        if (brett[von + vor] === "") {
            bauernzug(liste, von, von + vor, figur, "");
            if ((von >> 3) === (eigene === "w" ? 1 : 6) && brett[von + 2 * vor] === "")
                liste.push(neuerZug(von, von + 2 * vor, figur, "", "", "doppel"));
        }
        const schraeg = BAUERNSCHLAG[eigene][von];
        for (let i = 0; i < schraeg.length; i++) {
            const nach = schraeg[i];
            if (brett[nach] !== "") {
                if (FARBE[brett[nach]] !== eigene) bauernzug(liste, von, nach, figur, brett[nach]);
            } else if (nach === s.ep) {
                liste.push(neuerZug(von, nach, figur, eigene === "w" ? "p" : "P", "", "ep"));
            }
        }
        return;
    }

    const art = figur.toLowerCase();
    if (art === "n" || art === "k") {
        const ziele = art === "n" ? SPRINGER[von] : KOENIG[von];
        for (let i = 0; i < ziele.length; i++) {
            const nach = ziele[i];
            if (FARBE[brett[nach]] !== eigene) liste.push(neuerZug(von, nach, figur, brett[nach], "", ""));
        }
        if (art === "k") rochaden(s, von, liste);
        return;
    }

    const wege = art === "r" ? GERADE[von] : art === "b" ? SCHRAEG[von] : ALLE_RICHTUNGEN[von];
    for (let i = 0; i < wege.length; i++) {
        const strahl = wege[i];
        for (let j = 0; j < strahl.length; j++) {
            const nach = strahl[j];
            const ziel = brett[nach];
            if (FARBE[ziel] === eigene) break;
            liste.push(neuerZug(von, nach, figur, ziel, "", ""));
            if (ziel !== "") break;
        }
    }
}

// Ob das Zielfeld des Königs angegriffen ist, prüft erst "erlaubte"
function rochaden(s, von, liste) {
    const w = s.amZug === "w";
    const kurz = s.rochade.indexOf(w ? "K" : "k") >= 0;
    const lang = s.rochade.indexOf(w ? "Q" : "q") >= 0;
    if (!kurz && !lang) return;
    const brett = s.brett;
    const gegner = andere(s.amZug);
    if (angegriffenAuf(brett, von, gegner)) return;
    if (kurz && brett[von + 1] === "" && brett[von + 2] === "" && !angegriffenAuf(brett, von + 1, gegner))
        liste.push(neuerZug(von, von + 2, brett[von], "", "", "kurz"));
    if (lang && brett[von - 1] === "" && brett[von - 2] === "" && brett[von - 3] === "" && !angegriffenAuf(brett, von - 1, gegner))
        liste.push(neuerZug(von, von - 2, brett[von], "", "", "lang"));
}

function aufLinie(a, b) {
    const dx = a % 8 - b % 8, dy = (a >> 3) - (b >> 3);
    return dx === 0 || dy === 0 || dx === dy || dx === -dy;
}

// Legale Züge der Figuren auf den Feldern ab..bis
function erlaubte(s, ab, bis) {
    const kandidaten = [];
    for (let f = ab; f <= bis; f++)
        if (FARBE[s.brett[f]] === s.amZug) erzeuge(s, f, kandidaten);

    const brett = s.brett.slice(); // eine Kopie für alle Kandidaten, jeder wird zurückgenommen
    const gegner = andere(s.amZug);
    const koenig = koenigsfeld(s, s.amZug);
    const schach = angegriffenAuf(brett, koenig, gegner);
    const liste = [];
    for (let i = 0; i < kandidaten.length; i++) {
        const z = kandidaten[i];
        // Ohne Schach kann nur der König, en passant oder eine Figur auf einer Königslinie etwas aufdecken.
        if (!schach && z.von !== koenig && z.art !== "ep" && !aufLinie(koenig, z.von)) {
            liste.push(z);
            continue;
        }
        const vorher = brett[z.nach];
        const epFeld = z.art === "ep" ? z.nach + (s.amZug === "w" ? -8 : 8) : -1;
        brett[z.nach] = z.figur;
        brett[z.von] = "";
        if (epFeld >= 0) brett[epFeld] = "";
        if (!angegriffenAuf(brett, z.von === koenig ? z.nach : koenig, gegner)) liste.push(z);
        brett[z.von] = z.figur;
        brett[z.nach] = vorher;
        if (epFeld >= 0) brett[epFeld] = z.schlag;
    }
    return liste;
}

function legaleZuege(s) {
    return erlaubte(s, 0, 63);
}

function zuegeVon(s, feld) {
    return erlaubte(s, feld, feld);
}

// "zug" muss aus legaleZuege(s) stammen
function ziehe(s, zug) {
    const w = s.amZug === "w";
    const brett = s.brett.slice();
    brett[zug.von] = "";
    brett[zug.nach] = zug.umw ? (w ? zug.umw.toUpperCase() : zug.umw) : zug.figur;
    if (zug.art === "ep") {
        brett[zug.nach + (w ? -8 : 8)] = "";
    } else if (zug.art === "kurz") {
        brett[zug.nach - 1] = brett[zug.nach + 1];
        brett[zug.nach + 1] = "";
    } else if (zug.art === "lang") {
        brett[zug.nach + 1] = brett[zug.nach - 2];
        brett[zug.nach - 2] = "";
    }
    let rochade = s.rochade;
    if (rochade !== "-") {
        const weg = (RECHTE[zug.von] || "") + (RECHTE[zug.nach] || "");
        if (weg) rochade = rochade.split("").filter(r => weg.indexOf(r) < 0).join("") || "-";
    }
    return {
        brett: brett,
        amZug: w ? "b" : "w",
        rochade: rochade,
        ep: zug.art === "doppel" ? (zug.von + zug.nach) / 2 : -1,
        halb: zug.schlag || zug.figur === "P" || zug.figur === "p" ? 0 : s.halb + 1,
        zug: w ? s.zug : s.zug + 1
    };
}

function uci(zug) {
    return feldName(zug.von) + feldName(zug.nach) + zug.umw;
}

function ausUci(s, text) {
    if (typeof text !== "string") return null;
    const von = feldZahl(text.slice(0, 2));
    if (von < 0) return null;
    const zuege = zuegeVon(s, von);
    for (let i = 0; i < zuege.length; i++)
        if (uci(zuege[i]) === text) return zuege[i];
    return null;
}

// Zwei Stellungen mit gleichem Schlüssel gelten als Wiederholung
function schluessel(s) {
    let ep = "-";
    if (s.ep >= 0) {
        // Bauern, die nach s.ep schlagen könnten
        const von = BAUERNSCHLAG[andere(s.amZug)][s.ep];
        const bauer = s.amZug === "w" ? "P" : "p";
        for (let i = 0; i < von.length; i++)
            if (s.brett[von[i]] === bauer && zuegeVon(s, von[i]).some(z => z.art === "ep"))
                ep = feldName(s.ep);
    }
    return figurenText(s.brett) + " " + s.amZug + " " + s.rochade + " " + ep;
}

function perft(s, tiefe) {
    if (tiefe === 0) return 1;
    const zuege = legaleZuege(s);
    if (tiefe === 1) return zuege.length;
    let n = 0;
    for (let i = 0; i < zuege.length; i++) n += perft(ziehe(s, zuege[i]), tiefe - 1);
    return n;
}

// Bei unbrauchbarer Startstellung: keine Stellungen, fehler 0
function spieleNach(startFen, zuege) {
    let s = ausFen(startFen);
    if (!s) return { stellungen: [], fehler: 0 };
    const stellungen = [s];
    for (let i = 0; i < zuege.length; i++) {
        const z = ausUci(s, zuege[i]);
        if (!z) return { stellungen: stellungen, fehler: i };
        s = ziehe(s, z);
        stellungen.push(s);
    }
    return { stellungen: stellungen, fehler: -1 };
}

function feldfarbe(f) {
    return (f % 8 + (f >> 3)) % 2;
}

// Material einer Seite; laeufer[0] dunkle, laeufer[1] helle Felder
function material(s, farbe) {
    const m = { P: 0, N: 0, B: 0, R: 0, Q: 0, K: 0, laeufer: [0, 0] };
    for (let f = 0; f < 64; f++) {
        const p = s.brett[f];
        if (FARBE[p] !== farbe) continue;
        m[p.toUpperCase()]++;
        if (p === "B" || p === "b") m.laeufer[feldfarbe(f)]++;
    }
    return m;
}

// Tote Stellung: K–K, K+L–K, K+S–K oder nur Läufer gleicher Feldfarbe
function tot(s) {
    const w = material(s, "w"), b = material(s, "b");
    if (w.P + w.R + w.Q + b.P + b.R + b.Q) return false;
    const springer = w.N + b.N;
    if (springer) return springer === 1 && w.B + b.B === 0;
    return !(w.laeufer[0] + b.laeufer[0] && w.laeufer[1] + b.laeufer[1]);
}

// Kann "farbe" durch irgendeine Zugfolge noch mattsetzen? (FIDE 6.9, Gegenspiel darf beliebig schlecht sein)
function kannMattsetzen(s, farbe) {
    const m = material(s, farbe), g = material(s, andere(farbe));
    if (m.P || m.R || m.Q) return true;
    if (m.N) return m.N + m.B > 1 || g.P + g.N + g.B + g.R > 0;
    if (m.B) {
        const beide = (m.laeufer[0] + g.laeufer[0]) && (m.laeufer[1] + g.laeufer[1]);
        return !!beide || g.P + g.N > 0;
    }
    return false;
}

function lage(stellungen) {
    const s = stellungen[stellungen.length - 1];
    const schach = imSchach(s);
    const erg = { ende: "", sieger: "", schach: schach, antrag: "" };
    if (legaleZuege(s).length === 0) {
        erg.ende = schach ? "matt" : "patt";
        if (schach) erg.sieger = andere(s.amZug);
        return erg;
    }
    if (tot(s)) {
        erg.ende = "tot";
        return erg;
    }
    // Weiter zurück als bis zum letzten Bauern- oder Schlagzug kann sich nichts wiederholen.
    const hier = schluessel(s);
    const anfang = Math.max(0, stellungen.length - 1 - s.halb);
    let oft = 1;
    for (let i = stellungen.length - 3; i >= anfang; i -= 2)
        if (schluessel(stellungen[i]) === hier) oft++;

    if (oft >= 5) erg.ende = "fuenffach";
    else if (s.halb >= 150) erg.ende = "75zuege";
    else if (oft >= 3) erg.antrag = "dreifach";
    else if (s.halb >= 100) erg.antrag = "50zuege";
    return erg;
}
