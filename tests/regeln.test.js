"use strict";
const test = require("node:test");
const assert = require("node:assert");
const R = require("./lade.js").lade("regeln");

const rein = x => JSON.parse(JSON.stringify(x));
const ecke = fen => R.ausFen(fen);
function partie(fen, zuege) {
  const p = R.spieleNach(fen, zuege);
  assert.equal(p.fehler, -1);
  return p.stellungen;
}
const lage = (fen, zuege = []) => rein(R.lage(partie(fen, zuege)));
const mal = (n, zuege) => [].concat(...Array(n).fill(zuege));

const PERFT = [
  [R.START, 4, 197281],
  [R.START, 5, 4865609],
  ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862],
  ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4, 4085603],
  ["8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624],
  ["r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333],
  ["rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487],
  ["r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594],
];
for (const [fen, tiefe, soll] of PERFT)
  test(`Perft ${tiefe}: ${fen}`, () => assert.equal(R.perft(ecke(fen), tiefe), soll));

test("FEN hin und zurück", () => {
  for (const [fen] of PERFT) assert.equal(R.zuFen(ecke(fen)), fen);
});

test("unmögliche Stellungen", () => {
  for (const fen of [
    "", "8/8/8/8/8/8/8/8 w - - 0 1",
    "4k3/8/8/8/8/8/8/8 w - - 0 1",             // kein weißer König
    "4k3/8/8/8/8/8/8/3KK3 w - - 0 1",          // zwei
    "4k3/8/8/8/8/8/8/4RK2 w - - 0 1",          // Gegner im Schach
    "8/8/8/8/8/8/8/3kK3 w - - 0 1",            // Könige nebeneinander
    "P3k3/8/8/8/8/8/8/4K3 w - - 0 1",          // Bauer auf der 8.
    "4k3/8/8/8/8/8/8/p3K3 w - - 0 1",
    "4k3/9/8/8/8/8/8/4K3 w - - 0 1",
    "4k3/8/8/8/8/8/8/4K3 x - - 0 1",
    "4k3/pppppppp/p7/8/8/8/8/4K3 w - - 0 1",   // neun Bauern
    "4k3/8/8/8/8/PPPPPPPP/8/1QQ1K3 w - - 0 1", // zweite Dame trotz acht Bauern
    "4k3/8/8/8/8/8/8/4K3 w - - 0 12345678901",
  ]) assert.equal(R.ausFen(fen), null, fen);
});

test("umgewandelte Figuren sind möglich, solange Bauern dafür fehlen", () => {
  assert.ok(ecke("4k3/8/8/8/8/PPPPPPP1/8/1QQ1K3 w - - 0 1"));
  assert.ok(ecke("4k3/8/8/8/8/8/QQQQQQQQ/Q3K3 b - - 0 1"));
  assert.equal(ecke("4k3/8/8/8/8/8/QQQQQQQQ/QQ2K3 b - - 0 1"), null);
});

test("falsche Rochaderechte und en-passant-Felder werden bereinigt", () => {
  assert.equal(ecke("4k3/8/8/8/8/8/8/4K2R w KQkq - 0 1").rochade, "K");
  assert.equal(ecke("4k3/8/8/8/8/8/8/4K3 w KQkq e6 0 1").rochade, "-");
  assert.equal(ecke("4k3/8/8/8/8/8/8/4K3 w - e6 0 1").ep, -1);
});

test("Felder", () => {
  assert.equal(R.feldName(0), "a1");
  assert.equal(R.feldZahl("h8"), 63);
  assert.equal(R.feldZahl("i1"), -1);
});

test("Ziehen verändert die alte Stellung nicht", () => {
  const s = ecke(R.START);
  R.legaleZuege(s);
  R.ziehe(s, R.ausUci(s, "e2e4"));
  assert.equal(R.zuFen(s), R.START);
});

test("zuegeVon und ausUci", () => {
  const s = ecke(R.START);
  assert.equal(R.zuegeVon(s, R.feldZahl("g1")).length, 2);
  assert.equal(R.zuegeVon(s, R.feldZahl("e7")).length, 0);
  assert.equal(R.zuegeVon(s, R.feldZahl("e4")).length, 0);
  assert.equal(R.ausUci(s, "e2e5"), null);
  assert.equal(R.ausUci(s, "xx"), null);
});

test("Rochade und en passant ausführen", () => {
  let s = partie("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", ["e1g1", "e8c8"]).pop();
  assert.equal(R.zuFen(s), "2kr3r/8/8/8/8/8/8/R4RK1 w - - 2 2");
  s = partie("4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1", ["d7d5", "e5d6"]).pop();
  assert.equal(R.zuFen(s), "4k3/8/3P4/8/8/8/8/4K3 b - - 0 2");
});

test("geschlagener Turm nimmt das Rochaderecht", () => {
  const s = partie("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", ["a1a8"]).pop();
  assert.equal(s.rochade, "Kk");
});

test("Unterverwandlung", () => {
  const s = ecke("8/P6k/8/8/8/8/8/4K3 w - - 0 1");
  assert.deepEqual(rein(R.zuegeVon(s, R.feldZahl("a7")).map(R.uci)), ["a7a8q", "a7a8r", "a7a8b", "a7a8n"]);
  assert.equal(R.ziehe(s, R.ausUci(s, "a7a8n")).brett[56], "N");
  const b = ecke("4k3/8/8/8/8/8/p7/4K3 b - - 0 1");
  assert.equal(R.ziehe(b, R.ausUci(b, "a2a1r")).brett[0], "r");
});

test("spieleNach meldet den ersten falschen Zug", () => {
  const p = R.spieleNach(R.START, ["e2e4", "e2e4"]);
  assert.equal(p.fehler, 1);
  assert.equal(p.stellungen.length, 2);
});

test("Matt und Patt", () => {
  assert.deepEqual(lage(R.START, ["f2f3", "e7e5", "g2g4", "d8h4"]), { ende: "matt", sieger: "b", schach: true, antrag: "" });
  assert.deepEqual(lage("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), { ende: "patt", sieger: "", schach: false, antrag: "" });
});

const SPRINGER = ["g1f3", "g8f6", "f3g1", "f6g8"];

test("dreifache Wiederholung auf Antrag, fünffache beendet", () => {
  assert.equal(lage(R.START, SPRINGER).antrag, "");
  assert.equal(lage(R.START, mal(2, SPRINGER)).antrag, "dreifach");
  assert.equal(lage(R.START, mal(3, SPRINGER)).ende, "");
  assert.equal(lage(R.START, mal(4, SPRINGER)).ende, "fuenffach");
});

test("Wiederholung: verlorenes Rochaderecht macht die Stellung neu", () => {
  const fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
  const turm = ["h1g1", "h8g8", "g1h1", "g8h8"];
  assert.equal(lage(fen, mal(2, turm)).antrag, "");
  assert.equal(lage(fen, mal(2, turm).concat("h1g1")).antrag, "");
  assert.equal(lage(fen, mal(3, turm)).antrag, "dreifach");
});

const KOENIGE = ["a4a5", "e1d1", "a5a4", "d1e1"];

test("Wiederholung: gefesselter Bauer, en passant zählt nicht", () => {
  const fen = "8/8/8/8/k2p3R/8/4P3/4K3 w - - 0 1";
  const nach = partie(fen, ["e2e4"]).pop();
  assert.ok(nach.ep >= 0);
  assert.equal(R.legaleZuege(nach).some(z => z.art === "ep"), false);
  assert.ok(R.schluessel(nach).endsWith(" -"));
  assert.equal(lage(fen, ["e2e4"].concat(mal(2, KOENIGE))).antrag, "dreifach");
});

test("Wiederholung: mögliches en passant macht die Stellung neu", () => {
  const fen = "8/8/8/8/k2p4/8/4P3/4K3 w - - 0 1";
  assert.ok(R.schluessel(partie(fen, ["e2e4"]).pop()).endsWith(" e3"));
  assert.equal(lage(fen, ["e2e4"].concat(mal(2, KOENIGE))).antrag, "");
  assert.equal(lage(fen, ["e2e4"].concat(mal(3, KOENIGE))).antrag, "dreifach");
});

test("50 und 75 Züge", () => {
  const fen = halb => `4k3/8/8/8/8/8/8/R3K3 w - - ${halb} 80`;
  assert.equal(lage(fen(98), ["a1a2"]).antrag, "");
  assert.equal(lage(fen(99), ["a1a2"]).antrag, "50zuege");
  assert.equal(lage(fen(148), ["a1a2"]).ende, "");
  assert.equal(lage(fen(149), ["a1a2"]).ende, "75zuege");
});

test("Matt geht vor 75 Züge", () => {
  assert.equal(lage("6k1/5ppp/8/8/8/8/8/R5K1 w - - 149 100", ["a1a8"]).ende, "matt");
});

test("tote Stellungen", () => {
  const tot = fen => lage(fen).ende === "tot";
  assert.ok(tot("4k3/8/8/8/8/8/8/4K3 w - - 0 1"));
  assert.ok(tot("4k3/8/8/8/8/8/8/4KB2 w - - 0 1"));
  assert.ok(tot("4k3/8/8/8/8/8/8/4KN2 w - - 0 1"));
  assert.ok(tot("2b1k3/8/8/8/8/8/8/4KB2 w - - 0 1"));    // c8 und f1 hell
  assert.ok(tot("4k3/8/8/8/8/3B4/8/4KB2 w - - 0 1"));    // zwei gleichfarbige auf einer Seite
  assert.ok(!tot("5bk1/8/8/8/8/8/8/4KB2 w - - 0 1"));    // verschiedene Feldfarben
  assert.ok(!tot("4k3/8/8/8/8/8/8/3NKN2 w - - 0 1"));
  assert.ok(!tot("4kn2/8/8/8/8/8/8/4KN2 w - - 0 1"));
  assert.ok(!tot("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"));
});

test("kannMattsetzen", () => {
  const kann = (fen, farbe) => R.kannMattsetzen(ecke(fen), farbe);
  assert.ok(!kann("4k3/8/8/8/8/8/8/4K3 w - - 0 1", "w"));
  assert.ok(kann("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1", "w"));
  assert.ok(!kann("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1", "b"));
  assert.ok(!kann("4k3/8/8/8/8/8/8/4KN2 w - - 0 1", "w"));
  assert.ok(!kann("3qk3/8/8/8/8/8/8/4KN2 w - - 0 1", "w"));
  assert.ok(kann("3rk3/8/8/8/8/8/8/4KN2 w - - 0 1", "w"));
  assert.ok(kann("4k3/8/8/8/8/8/8/3NKN2 w - - 0 1", "w"));
  assert.ok(!kann("4k3/8/8/8/8/8/8/4KB2 w - - 0 1", "w"));
  assert.ok(kann("4k3/4p3/8/8/8/8/8/4KB2 w - - 0 1", "w"));
  assert.ok(kann("2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1", "w"));
});
