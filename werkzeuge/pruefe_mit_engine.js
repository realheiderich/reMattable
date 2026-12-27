// Prüft die Lektionen mit Stockfish: Ist jede erlaubte Lösung so gut wie der beste Zug, und fehlt kein gleich guter?
// Auffälliges wird mit zehnfacher Tiefe nachgerechnet. Aufruf: node werkzeuge/pruefe_mit_engine.js [knoten] [arbeiter]
"use strict";
const { lade, ladeDaten } = require("../tests/lade.js");
const { Engine, parallel } = require("./stockfish.js");
const Regeln = lade("regeln");
const Notation = lade("notation");
const { LEKTIONEN } = ladeDaten("lektionen");
const KNOTEN = +(process.argv[2] || 300000);
const ARBEITER = +(process.argv[3] || 4);

// Gewinnchance in Prozent; Matt zählt je nach Länge knapp über bzw. unter allem anderen.
const chance = l => l.matt !== null ? (l.matt > 0 ? 101 - l.matt / 100 : -1 - l.matt / 100) : 100 / (1 + Math.exp(-0.00368208 * l.cp));
const zeige = (s, l) => Notation.san(s, Regeln.ausUci(s, l.zug), "de") + " (" + (l.matt !== null ? "#" + l.matt : (l.cp / 100).toFixed(2)) + ")";

function beurteile(a, alle) {
  const s = Regeln.ausFen(a.fen), best = chance(alle[0]), probleme = [];
  if (a.ziel) {
    const eigene = s.amZug === a.seite ? best : 100 - best;
    if (a.ziel === "remis" ? Math.abs(eigene - 50) >= 8 : eigene <= 90) probleme.push("Ziel " + a.ziel + " passt nicht");
    return probleme;
  }
  for (const zug of a.erlaubt) {
    const l = alle.find(x => x.zug === zug);
    if (!l) probleme.push(Notation.san(s, Regeln.ausUci(s, zug), "de") + " nicht unter den besten 6");
    else if (best - chance(l) > (a.lernender ? 4 : 12)) probleme.push(zeige(s, l) + " ist schwächer");
  }
  if (a.lernender && !(a.jedesMatt && alle[0].matt === 1)) {
    for (const l of alle) {
      if (!a.erlaubt.includes(l.zug) && best - chance(l) < (alle[0].matt !== null ? 0.005 : 4)) probleme.push(zeige(s, l) + " fehlt");
    }
  }
  return probleme;
}

const aufgaben = [];
for (const lektion of LEKTIONEN) {
  lektion.schritte.forEach((schritt, i) => {
    const ort = lektion.id + " Schritt " + (i + 1);
    if (schritt.art === "ausspielen") aufgaben.push({ ort, fen: schritt.fen, ziel: schritt.ziel, seite: schritt.seite, text: schritt.text });
    if (schritt.art !== "zug") return;
    let s = Regeln.ausFen(schritt.fen);
    schritt.linie.forEach((teil, j) => {
      const erlaubt = Array.isArray(teil) ? teil : [teil];
      if (Regeln.legaleZuege(s).length > 1) {
        aufgaben.push({ ort: ort + ", Halbzug " + (j + 1), fen: Regeln.zuFen(s), erlaubt, lernender: j % 2 === 0, jedesMatt: schritt.matt, text: schritt.text });
      }
      s = Regeln.ziehe(s, Regeln.ausUci(s, erlaubt[0]));
    });
  });
}

(async () => {
  const neu = async () => { const e = new Engine({ Threads: 1, Hash: 64, MultiPV: 6 }); await e.bereit; return e; };
  const erste = await parallel(aufgaben, ARBEITER, neu, async (e, a) => beurteile(a, await e.linien(a.fen, KNOTEN)));
  const verdacht = aufgaben.filter((a, i) => erste[i].length);
  const zweite = await parallel(verdacht, ARBEITER, neu, async (e, a) => {
    const alle = await e.linien(a.fen, KNOTEN * 10);
    return { bester: zeige(Regeln.ausFen(a.fen), alle[0]), probleme: beurteile(a, alle) };
  });
  let auffaellig = 0;
  verdacht.forEach((a, i) => {
    if (!zweite[i].probleme.length) return;
    auffaellig++;
    console.log(`${a.ort}: bester ${zweite[i].bester}; ${zweite[i].probleme.join("; ")}\n   ${a.fen} | ${a.text}`);
  });
  console.log(`${aufgaben.length} Stellungen geprüft, ${verdacht.length} nachgerechnet, ${auffaellig} auffällig`);
})();
