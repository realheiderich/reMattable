// Stockfish am Mac für Prüfprogramme: ein Prozess je Arbeiter, mehrere Arbeiter gleichzeitig.
"use strict";
const { spawn } = require("child_process");
const path = require("path");
const readline = require("readline");
const PFAD = path.join(__dirname, "..", ".werkzeuge/sf-mac/stockfish/stockfish-macos-universal");

function starte(aufZeile) {
  const p = spawn(PFAD);
  readline.createInterface({ input: p.stdout }).on("line", z => aufZeile(z));
  return { sende: text => p.stdin.write(text), ende: () => p.stdin.end("quit\n") };
}

class Engine {
  constructor(optionen) {
    this.warter = null;
    this.p = starte(z => { if (this.warter) this.warter(z); });
    this.bereit = this.frage([...Object.entries(optionen || {}).map(([n, w]) => `setoption name ${n} value ${w}`), "isready"], z => z === "readyok");
  }
  frage(befehle, ende) {
    return new Promise(fertig => {
      const alle = [];
      this.warter = z => { alle.push(z); if (ende(z)) { this.warter = null; fertig(alle); } };
      this.p.sende(befehle.join("\n") + "\n");
    });
  }
  // Beste Züge aus Sicht des Ziehenden: [{zug, cp|null, matt|null}]
  async linien(fen, knoten) {
    const alle = await this.frage(["position fen " + fen, "go nodes " + knoten], z => z.startsWith("bestmove"));
    const beste = new Map();
    for (const z of alle) {
      const m = / multipv (\d+) score (cp|mate) (-?\d+) .*? pv (\S+)/.exec(z);
      if (m) beste.set(+m[1], { zug: m[4], cp: m[2] === "cp" ? +m[3] : null, matt: m[2] === "mate" ? +m[3] : null });
    }
    return [...beste.values()];
  }
  ende() { this.p.ende(); }
}

// Arbeitet die Liste mit n Arbeitern ab; neu() erzeugt je Arbeiter ein Hilfsmittel, das am Ende geschlossen wird.
async function parallel(liste, n, neu, arbeit) {
  const ergebnis = new Array(liste.length);
  let naechster = 0;
  await Promise.all(Array.from({ length: Math.min(n, liste.length) }, async () => {
    const hilfe = await neu();
    while (naechster < liste.length) { const i = naechster++; ergebnis[i] = await arbeit(hilfe, liste[i], i); }
    hilfe.ende();
  }));
  return ergebnis;
}
module.exports = { Engine, starte, parallel };
