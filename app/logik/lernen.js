.pragma library

// "jetzt" in Millisekunden; alle Funktionen liefern neue Objekte.

var ABSTAENDE = [1, 3, 7, 16, 35, 90]; // Tage je Stufe 0–5
var FENSTER = 20;                      // Versuche je Thema
var MINDESTENS = 8;                    // Versuche, ab denen ein Thema als Schwäche zählen kann

function neueWertung(start) {
    return { wert: start || 800, zahl: 0 };
}

// Nur für den ersten Versuch einer Aufgabe aufrufen
function werteAufgabe(wertung, aufgabenWert, richtig) {
    const erwartet = 1 / (1 + Math.pow(10, (aufgabenWert - wertung.wert) / 400));
    const k = wertung.zahl < 20 ? 60 : wertung.zahl < 100 ? 32 : 16;
    return { wert: Math.round(wertung.wert + k * ((richtig ? 1 : 0) - erwartet)), zahl: wertung.zahl + 1 };
}

// Beginn des lokalen Kalendertags "tage" nach "jetzt"
function tag(jetzt, tage) {
    const d = new Date(jetzt);
    return new Date(d.getFullYear(), d.getMonth(), d.getDate() + tage).getTime();
}

function neueKarte(id, jetzt) {
    return { id: id, stufe: 0, faellig: tag(jetzt, ABSTAENDE[0]) };
}

function beantwortet(karte, richtig, jetzt) {
    if (richtig && karte.stufe >= ABSTAENDE.length - 1)
        return Object.assign({}, karte, { gelernt: true });
    const stufe = richtig ? karte.stufe + 1 : 0;
    return Object.assign({}, karte, { stufe: stufe, faellig: tag(jetzt, ABSTAENDE[stufe]), gelernt: false });
}

function faellige(karten, jetzt) {
    return karten.filter(k => !k.gelernt && k.faellig <= jetzt).sort((a, b) => a.faellig - b.faellig);
}

// themen: {name: {richtig, falsch, letzte: "1101…"}}; "namen" sind die Themen der Aufgabe
function themaBeantwortet(themen, namen, richtig) {
    const neu = Object.assign({}, themen);
    for (let i = 0; i < namen.length; i++) {
        const alt = neu[namen[i]];
        const letzte = ((alt ? alt.letzte : "") + (richtig ? "1" : "0")).slice(-FENSTER);
        const treffer = letzte.split("1").length - 1;
        neu[namen[i]] = { richtig: treffer, falsch: letzte.length - treffer, letzte: letzte };
    }
    return neu;
}

// Themennamen, schlechteste Quote zuerst; fehlerfreie zählen nicht
function schwaechen(themen) {
    const quote = n => themen[n].richtig / (themen[n].richtig + themen[n].falsch);
    return Object.keys(themen)
        .filter(n => themen[n].richtig + themen[n].falsch >= MINDESTENS && themen[n].falsch > 0)
        .sort((a, b) => quote(a) - quote(b) || themen[b].falsch - themen[a].falsch);
}

// liste: [{id, wertung, …}], wertung: {wert} der Person, gesehen: zuletzt gesehene ids.
// Ist im Bereich ±100 nichts Ungesehenes, wird er schrittweise weiter; erst dann kommt Gesehenes wieder.
function naechste(liste, wertung, gesehen, zufall) {
    if (!liste.length) return null;
    const bekannt = {};
    for (let i = 0; i < gesehen.length; i++) bekannt[gesehen[i]] = true;
    let vorrat = liste.filter(a => !bekannt[a.id]);
    if (!vorrat.length) vorrat = liste;
    const abstand = a => Math.abs(a.wertung - wertung.wert);
    const naechster = vorrat.reduce((m, a) => Math.min(m, abstand(a)), Infinity);
    const weite = Math.max(100, Math.ceil(naechster / 100) * 100);
    const passend = vorrat.filter(a => abstand(a) <= weite);
    return passend[Math.floor(zufall() * passend.length)];
}
