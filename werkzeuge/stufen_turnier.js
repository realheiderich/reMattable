// Lässt Spielstufen gegeneinander antreten; gespielt wird über app/logik/maschine.js wie in der App.
// Aufruf: node werkzeuge/stufen_turnier.js [partien je Paar] [arbeiter] [paare, z. B. 1-2,5-6]
"use strict";
const { lade } = require("../tests/lade.js");
const { Engine, starte, parallel } = require("./stockfish.js");
const Regeln = lade("regeln");
const Maschine = lade("maschine");
const PARTIEN = +(process.argv[2] || 10);
const ARBEITER = +(process.argv[3] || 4);
const PAARE = process.argv[4] ? process.argv[4].split(",").map(p => p.split("-").map(Number)) : Array.from({ length: 11 }, (_, i) => [i + 1, i + 2]);
const MAX = 160; // Halbzüge, danach entscheidet die Engine

function zufallAus(saat) { // mulberry32, damit Läufe wiederholbar sind
  return () => { saat = (saat + 0x6D2B79F5) | 0; let t = Math.imul(saat ^ (saat >>> 15), 1 | saat); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

async function spieler() {
  let maschine;
  const p = starte(z => maschine.empfange(z));
  maschine = Maschine.neu(p.sende);
  const richter = new Engine({ Threads: 1, Hash: 16 });
  await richter.bereit;
  return { zug: w => new Promise(f => maschine.spiele(w, f)), richter, ende() { p.ende(); richter.ende(); } };
}

async function partie(h, auftrag) {
  const zufall = zufallAus(auftrag.saat);
  const zuege = [];
  let s = Regeln.ausFen(Regeln.START);
  const stellungen = [s];
  for (let i = 0; i < 4; i++) { // vier zufällige Halbzüge, damit nicht jede Partie gleich verläuft
    const l = Regeln.legaleZuege(s), z = l[Math.floor(zufall() * l.length)];
    zuege.push(Regeln.uci(z)); s = Regeln.ziehe(s, z); stellungen.push(s);
  }
  while (true) {
    const lage = Regeln.lage(stellungen);
    if (lage.ende) return lage.sieger === "" ? 0.5 : +(lage.sieger === "w");
    if (lage.antrag) return 0.5;
    if (zuege.length >= MAX) {
      const l = (await h.richter.linien(Regeln.zuFen(s), 50000))[0];
      const cp = (l.matt !== null ? Math.sign(l.matt) * 9999 : l.cp) * (s.amZug === "w" ? 1 : -1);
      return cp > 200 ? 1 : cp < -200 ? 0 : 0.5;
    }
    const stufe = s.amZug === "w" ? auftrag.weiss : auftrag.schwarz;
    const uci = await h.zug({ startFen: Regeln.START, zuege: zuege.slice(), stufe, zufall });
    const z = uci && Regeln.ausUci(s, uci);
    if (!z) throw new Error("Stufe " + stufe + " liefert keinen legalen Zug: " + uci + " in " + Regeln.zuFen(s));
    zuege.push(uci); s = Regeln.ziehe(s, z); stellungen.push(s);
  }
}

(async () => {
  const auftraege = [];
  PAARE.forEach(([a, b], n) => { for (let i = 0; i < PARTIEN; i++) auftraege.push({ a, b, saat: 1000 * n + (i >> 1), weiss: i % 2 ? a : b, schwarz: i % 2 ? b : a }); });
  const punkte = await parallel(auftraege, ARBEITER, spieler, partie);
  for (const [a, b] of PAARE) {
    let p = 0;
    auftraege.forEach((t, i) => { if (t.a === a && t.b === b) p += t.weiss === b ? punkte[i] : 1 - punkte[i]; });
    console.log(`Stufe ${b} gegen ${a}: ${p} von ${PARTIEN}`);
  }
})();
