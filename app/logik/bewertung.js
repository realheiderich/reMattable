.pragma library

// Bewertung: {cp, matt} aus Sicht von Weiß; matt = 0 trägt "sieger".
// Formeln wie von Lichess veröffentlicht.

function c(cp) {
    return 2 / (1 + Math.exp(-0.00368208 * cp)) - 1;
}

// 1: "farbe" setzt matt, -1: "farbe" wird mattgesetzt, 0: kein Matt
function mattFuer(bew, farbe) {
    if (bew.matt === null || bew.matt === undefined) return 0;
    if (bew.matt === 0) return bew.sieger === farbe ? 1 : -1;
    return (bew.matt > 0) === (farbe === "w") ? 1 : -1;
}

// Gewinnaussicht von Weiß in Prozent
function gewinn(bew) {
    const matt = mattFuer(bew, "w");
    const cp = matt ? matt * 1000 : Math.max(-1000, Math.min(1000, bew.cp));
    return 50 + 50 * c(cp);
}

// Urteil über den Zug von "farbe"; "istBester": der gespielte Zug war der beste
function urteil(vorher, nachher, farbe, istBester) {
    if (istBester) return "";
    const v = mattFuer(vorher, farbe), n = mattFuer(nachher, farbe);
    const vorz = farbe === "w" ? 1 : -1;
    if (!v && !n) {
        const verlust = c(vorz * vorher.cp) - c(vorz * nachher.cp);
        return verlust >= 0.3 ? "patzer" : verlust >= 0.2 ? "fehler" : verlust >= 0.1 ? "ungenau" : "";
    }
    if (n === -1 && v !== -1) {
        if (v === 1) return "patzer";
        const cp = vorz * vorher.cp;
        return cp < -999 ? "ungenau" : cp < -700 ? "fehler" : "patzer";
    }
    if (v === 1 && !n) {
        const cp = vorz * nachher.cp;
        return cp > 999 ? "ungenau" : cp > 700 ? "fehler" : "patzer";
    }
    return "";
}

// Gewinnaussichten in Prozent aus Sicht des Ziehenden
function zugGenauigkeit(winVorher, winNachher) {
    if (winNachher >= winVorher) return 100;
    const wert = 103.1668100711649 * Math.exp(-0.04354415386753951 * (winVorher - winNachher)) - 3.166924740191411 + 1;
    return Math.max(0, Math.min(100, wert));
}

function streuung(werte) {
    const mittel = werte.reduce((a, b) => a + b, 0) / werte.length;
    return Math.sqrt(werte.reduce((a, b) => a + (b - mittel) * (b - mittel), 0) / werte.length);
}

// "bewertungen": eine je Stellung, mit der Startstellung; "beginnt": wer dort am Zug ist (Vorgabe Weiß).
// null, wenn "farbe" nicht gezogen hat.
function partieGenauigkeit(bewertungen, farbe, beginnt) {
    const n = bewertungen.length;
    if (n < 2) return null;
    const win = bewertungen.map(gewinn);
    const groesse = Math.max(2, Math.min(8, Math.floor((n - 1) / 10)));

    const fenster = [];
    for (let i = 0; i < groesse - 2; i++) fenster.push(win.slice(0, groesse));
    for (let i = 0; i + groesse <= n; i++) fenster.push(win.slice(i, i + groesse));

    let summe = 0, gewichte = 0, kehrwerte = 0, zahl = 0;
    let amZug = beginnt || "w";
    for (let i = 0; i < n - 1; i++) {
        if (amZug === farbe) {
            const w = amZug === "w";
            const wert = zugGenauigkeit(w ? win[i] : 100 - win[i], w ? win[i + 1] : 100 - win[i + 1]);
            const gewicht = Math.max(0.5, Math.min(12, streuung(fenster[i])));
            summe += wert * gewicht;
            gewichte += gewicht;
            kehrwerte += 1 / Math.max(1, wert);
            zahl++;
        }
        amZug = amZug === "w" ? "b" : "w";
    }
    if (!zahl) return null;
    return (summe / gewichte + zahl / kehrwerte) / 2;
}
