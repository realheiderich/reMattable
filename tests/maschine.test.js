"use strict";
const test = require("node:test");
const assert = require("node:assert");
const lade = require("./lade.js").lade;
const M = lade("maschine");
const R = lade("regeln");

const rein = x => JSON.parse(JSON.stringify(x));
const START = R.START;

// Nachgestellte Engine: Antworten kommen erst, wenn der Test sie ausliefert.
// Wie Stockfish antwortet sie auf "isready" sofort; nur "ucinewgame", "setoption" und "go" warten auf das Ende
// der laufenden Suche. "alt" ist das bestmove einer Suche, die beim Start noch lief.
function engine(opt = {}) {
  const e = { gesendet: [], post: [], stellung: null, sucht: false };
  e.sende = text => {
    for (const z of text.split("\n").filter(Boolean)) {
      e.gesendet.push(z);
      if (opt.alt && /^(ucinewgame|setoption|go)/.test(z)) {
        e.post.push(opt.alt);
        opt.alt = "";
      }
      if (z === "isready") e.post.push("readyok");
      else if (z.startsWith("position fen ")) {
        const [fen, zuege] = z.slice(13).split(" moves ");
        const p = R.spieleNach(fen, zuege ? zuege.split(" ") : []);
        assert.equal(p.fehler, -1, "illegaler Zug gesendet");
        e.stellung = p.stellungen[p.stellungen.length - 1];
      } else if (z.startsWith("go")) {
        assert.ok(!e.sucht, "go während laufender Suche");
        e.sucht = true;
        if (!opt.stumm) e.antworte();
      } else if (z === "stop" && e.sucht && opt.stumm) e.antworte();
    }
  };
  e.antworte = () => {
    const zuege = Array.from(R.legaleZuege(e.stellung), R.uci);
    const zeilen = [
      `info depth 1 multipv 1 score cp 5 pv ${zuege[0]}`,
      `info depth 2 multipv 1 score cp 33 nodes 9 pv ${zuege[0]}`,
      `info depth 2 multipv 2 score mate -2 pv ${zuege[1]}`,
      `info depth 3 multipv 1 score cp 900 lowerbound pv ${zuege[1]}`,
      "info string egal",
      `bestmove ${zuege[0]} ponder e7e5`,
    ];
    if (opt.einzeln) e.post.push(...zeilen);
    else e.post.push(zeilen.join("\n") + "\n");
  };
  // liefert aus; eine Suche gilt mit ihrem bestmove als beendet
  e.liefere = m => {
    while (e.post.length) {
      const t = e.post.shift();
      if (t.includes("bestmove")) e.sucht = false;
      m.empfange(t);
    }
  };
  return e;
}
function aufbau(opt) {
  const e = engine(opt);
  const m = M.neu(e.sende);
  return { e, m };
}
const wunsch = (zuege = [], mehr = {}) => Object.assign({ startFen: START, zuege, knoten: 100, linien: 2 }, mehr);
const zaehle = (e, anfang) => e.gesendet.filter(z => z.startsWith(anfang)).length;

for (const einzeln of [false, true])
  test(`bewerten, Zeilen ${einzeln ? "einzeln" : "gebündelt"}, Sicht von Weiß`, () => {
    const { e, m } = aufbau({ einzeln });
    const erg = [];
    m.bewerte(wunsch(), x => erg.push(rein(x)));
    m.bewerte(wunsch(["e2e4"]), x => erg.push(rein(x)));
    e.liefere(m);
    assert.equal(erg.length, 2);
    assert.equal(erg[0].bester, erg[0].linien[0].zuege[0]);
    assert.deepEqual(erg[0].linien.map(l => l.bew), [{ cp: 33, matt: null }, { cp: null, matt: -2 }]);
    assert.deepEqual(erg[1].linien.map(l => l.bew), [{ cp: -33, matt: null }, { cp: null, matt: 2 }]);
    assert.ok(e.gesendet.includes(`position fen ${START} moves e2e4`));
    assert.ok(e.gesendet.includes("go nodes 100"));
  });

test("Einstellungen nur bei Änderung und nach Neustart", () => {
  const { e, m } = aufbau();
  const lauf = f => { f(); e.liefere(m); };
  lauf(() => m.bewerte(wunsch(), () => {}));
  assert.equal(zaehle(e, "setoption"), 4);
  lauf(() => m.bewerte(wunsch(), () => {}));
  assert.equal(zaehle(e, "setoption"), 4);
  lauf(() => m.spiele(wunsch([], { stufe: 6 }), () => {}));
  assert.deepEqual(e.gesendet.filter(z => z.startsWith("setoption")).slice(4), [
    "setoption name Threads value 1", "setoption name MultiPV value 1",
    "setoption name UCI_LimitStrength value true", "setoption name UCI_Elo value 1320"]);
  m.neuGestartet();
  lauf(() => m.spiele(wunsch([], { stufe: 6 }), () => {}));
  assert.equal(zaehle(e, "setoption"), 13);
});

test("Spielstufen", () => {
  for (const [stufe, go, linien] of [[1, "go nodes 6000", 256], [6, "go depth 10 movetime 1000", 1], [12, "go movetime 2000", 1]]) {
    const { e, m } = aufbau();
    let zug;
    m.spiele(wunsch([], { stufe, zufall: () => 0.5 }), x => zug = x);
    e.liefere(m);
    assert.ok(R.ausUci(R.ausFen(START), zug), `Stufe ${stufe}: ${zug}`);
    assert.ok(e.gesendet.includes(go));
    assert.ok(e.gesendet.includes(`setoption name MultiPV value ${linien}`));
  }
});

test("Abbruch: verspätetes bestmove trifft nie den nächsten Auftrag", () => {
  const { e, m } = aufbau({ stumm: true });
  const erg = [];
  m.bewerte(wunsch(), () => erg.push("a"));
  m.bewerte(wunsch(), () => erg.push("wartend"));
  e.liefere(m);                       // readyok, Suche a läuft
  m.abbrechen();                      // stop: bestmove von a ist unterwegs
  m.bewerte(wunsch(["e2e4"]), x => erg.push(x.bester));
  assert.equal(zaehle(e, "go"), 1, "erst nach dem alten bestmove weiter");
  e.liefere(m);
  assert.deepEqual(erg, []);
  assert.equal(zaehle(e, "go"), 2);
  e.antworte();
  e.liefere(m);
  assert.equal(erg.length, 1);
  assert.equal(e.stellung.amZug, "b");
  assert.ok(R.ausUci(e.stellung, erg[0]));
});

test("alte Suche beim ersten Auftrag, fremdes und überzähliges bestmove", () => {
  const { e, m } = aufbau({ stumm: true });
  const erg = [];
  m.bewerte(wunsch(), x => erg.push(x.bester));
  m.empfange("info multipv 1 score cp 1 pv a2a3\nbestmove a2a3\n"); // vor readyok
  e.liefere(m);
  m.empfange("bestmove e7e5\n");      // in dieser Stellung unmöglich
  assert.deepEqual(erg, []);
  e.antworte();
  e.liefere(m);
  m.empfange("bestmove a2a3\n");
  assert.equal(erg.length, 1);
});

test("Abbruch vor readyok", () => {
  const { e, m } = aufbau();
  const erg = [];
  m.bewerte(wunsch(), () => erg.push("a"));
  m.abbrechen();
  m.bewerte(wunsch(), () => erg.push("b"));
  e.liefere(m);
  assert.deepEqual(erg, ["b"]);
  assert.equal(zaehle(e, "go"), 1);
});

test("Neustart mitten in der Suche: zweimal wiederholen, dann null", () => {
  const { e, m } = aufbau({ stumm: true });
  const erg = [];
  m.bewerte(wunsch(), x => erg.push(x));
  e.liefere(m);
  const neustart = () => { e.sucht = false; m.neuGestartet(); e.liefere(m); };
  neustart();
  neustart();
  assert.equal(zaehle(e, "go"), 3);
  assert.equal(zaehle(e, "position"), 3);
  assert.equal(zaehle(e, "setoption name Threads"), 3);
  assert.deepEqual(erg, []);
  neustart();
  assert.deepEqual(erg, [null]);
  assert.equal(zaehle(e, "go"), 3);
  m.bewerte(wunsch(), x => erg.push(x.bester));
  e.antworte();
  e.liefere(m);
  assert.equal(erg.length, 2);
});

test("alte Suche: ihr bestmove zählt nicht, auch wenn der Zug hier möglich wäre", () => {
  const { e, m } = aufbau({ stumm: true, alt: "info multipv 1 score cp 700 pv g1f3\nbestmove g1f3\n" });
  const erg = [];
  m.bewerte(wunsch(), x => erg.push(x.bester));
  e.liefere(m);
  assert.deepEqual(erg, []);
  assert.equal(zaehle(e, "go"), 1);
  e.antworte();
  e.liefere(m);
  assert.deepEqual(erg, [Array.from(R.legaleZuege(R.ausFen(START)), R.uci)[0]]);
});

test("Auftrag erreicht das neue Programm vor der Meldung über den Neustart: nur die Wiederholung zählt", () => {
  const { e, m } = aufbau({ stumm: true });
  const erg = [];
  m.bewerte(wunsch(), x => erg.push(x));
  e.liefere(m);
  m.neuGestartet();                   // die Suche läuft schon, "stop" beendet sie
  e.liefere(m);
  assert.deepEqual(erg, []);
  assert.equal(zaehle(e, "go"), 2);
  e.antworte();
  e.liefere(m);
  e.liefere(m);
  assert.equal(erg.length, 1);
});

test("der beste Zug steht vorn, auch wenn seine Zeile fehlt oder weiter hinten steht", () => {
  const { e, m } = aufbau({ stumm: true });
  const lauf = bester => {
    let erg;
    m.bewerte(wunsch(), x => erg = rein(x));
    e.liefere(m);
    e.sucht = false;
    m.empfange("info multipv 1 score cp 30 pv e2e4 e7e5\ninfo multipv 2 score cp 20 pv d2d4 d7d5\nbestmove " + bester + "\n");
    return erg.linien.map(l => [l.zuege.join(" "), l.bew.cp]);
  };
  assert.deepEqual(lauf("e2e4"), [["e2e4 e7e5", 30], ["d2d4 d7d5", 20]]);
  assert.deepEqual(lauf("d2d4"), [["d2d4 d7d5", 30], ["e2e4 e7e5", 30]]);
  assert.deepEqual(lauf("g1f3"), [["g1f3", 30], ["e2e4 e7e5", 30], ["d2d4 d7d5", 20]]);
});

test("Neustart nach Abbruch wiederholt nichts", () => {
  const { e, m } = aufbau({ stumm: true });
  let n = 0;
  m.bewerte(wunsch(), () => n++);
  e.liefere(m);
  m.abbrechen();
  e.post.length = 0;
  e.sucht = false;
  m.neuGestartet();
  assert.equal(n, 0);
  assert.equal(zaehle(e, "go"), 1);
});

test("beendete Stellungen und illegale Züge ohne Engine", () => {
  const { e, m } = aufbau();
  const erg = [];
  const matt = ["f2f3", "e7e5", "g2g4", "d8h4"];
  m.bewerte(wunsch(matt), x => erg.push(rein(x)));
  m.spiele(wunsch(matt, { stufe: 3 }), x => erg.push(x));
  m.bewerte(wunsch([], { startFen: "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1" }), x => erg.push(rein(x)));
  m.bewerte(wunsch(["e2e5"]), x => erg.push(x));
  m.spiele(wunsch([], { stufe: 13 }), x => erg.push(x));
  assert.deepEqual(erg, [
    { linien: [{ bew: { cp: null, matt: 0, sieger: "b" }, zuege: [] }], bester: "" },
    null,
    { linien: [{ bew: { cp: 0, matt: null }, zuege: [] }], bester: "" },
    null,
    null,
  ]);
  assert.deepEqual(e.gesendet, []);
});

test("bestmove (none)", () => {
  const { e, m } = aufbau({ stumm: true });
  const erg = [];
  m.spiele(wunsch([], { stufe: 12 }), x => erg.push(x));
  e.liefere(m);
  m.empfange("bestmove (none)\n");
  assert.deepEqual(erg, [null]);
});

test("fertig darf gleich den nächsten Auftrag geben", () => {
  const { e, m } = aufbau();
  let n = 0;
  const lauf = () => m.bewerte(wunsch(), () => { if (++n < 3) lauf(); });
  lauf();
  e.liefere(m);
  assert.equal(n, 3);
});

test("mit Uhr nimmt sich der Computer höchstens ein Zwanzigstel der Restzeit", () => {
  const go = (stufe, rest) => {
    const e = engine(), m = M.neu(e.sende);
    e.post.push("");
    m.spiele(Object.assign({ startFen: START, zuege: [], stufe, zufall: () => 0.5 }, rest === undefined ? {} : { rest }), () => {});
    while (e.post.length) m.empfange(e.post.shift() + "\n");
    return e.gesendet.filter(z => z.startsWith("go")).join();
  };
  assert.equal(go(12), "go movetime 2000");
  assert.equal(go(12, 600000), "go movetime 2000");
  assert.equal(go(12, 10000), "go movetime 500");
  assert.equal(go(12, 0), "go movetime 50");
  assert.equal(go(6, 600000), "go depth 10 movetime 1000");
  assert.equal(go(6, 4000), "go depth 10 movetime 200");
  assert.equal(go(1, 600000), go(1));
  assert.equal(go(1, 4000), go(1) + " movetime 200");
});
