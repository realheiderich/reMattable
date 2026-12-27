"use strict";
const test = require("node:test");
const assert = require("node:assert");
const { lade } = require("./lade.js");
const N = lade("notation");
const R = lade("regeln");

function san(fen, uci, sprache = "en") {
  const s = R.ausFen(fen);
  return N.san(s, R.ausUci(s, uci), sprache);
}

test("einfache Züge, Schlagen, Sprachen", () => {
  assert.equal(san(R.START, "e2e4"), "e4");
  assert.equal(san(R.START, "g1f3"), "Nf3");
  assert.equal(san(R.START, "g1f3", "de"), "Sf3");
  assert.equal(san("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5"), "exd5");
  assert.equal(san("4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1", "d7d5"), "d5");
});

test("Schach, Matt, Rochade, Verwandlung", () => {
  assert.equal(san("4k3/8/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", "de"), "Ta8+");
  assert.equal(san("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", "a1a8"), "Ra8#");
  assert.equal(san("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1"), "O-O");
  assert.equal(san("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8"), "O-O-O");
  assert.equal(san("5k2/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1"), "O-O+");
  assert.equal(san("8/P6k/8/8/8/8/8/4K3 w - - 0 1", "a7a8n", "de"), "a8=S");
  assert.equal(san("1r5k/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8q", "de"), "axb8=D+");
});

test("Eindeutigkeit: Linie", () => {
  assert.equal(san("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1", "b1d2"), "Nbd2");
  assert.equal(san("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1", "f1d2", "de"), "Sfd2");
});

test("Eindeutigkeit: Reihe", () => {
  assert.equal(san("4k3/8/8/R7/8/8/8/R3K3 w - - 0 1", "a1a3"), "R1a3");
  assert.equal(san("4k3/8/8/R7/8/8/8/R3K3 w - - 0 1", "a5a3"), "R5a3");
});

test("Eindeutigkeit: Linie und Reihe", () => {
  assert.equal(san("1k6/8/8/8/4Q2Q/8/8/K6Q w - - 0 1", "h4e1"), "Qh4e1");
});

test("Fesselung hebt die Mehrdeutigkeit auf", () => {
  // Der Springer c3 ist durch den Läufer b4 gefesselt.
  assert.equal(san("4k3/8/8/8/1b6/2N5/8/4K1N1 w - - 0 1", "g1e2"), "Ne2");
});

test("ausSan", () => {
  const lies = (fen, text) => {
    const z = N.ausSan(R.ausFen(fen), text);
    return z && R.uci(z);
  };
  assert.equal(lies(R.START, "e4"), "e2e4");
  assert.equal(lies(R.START, "Nf3!"), "g1f3");
  assert.equal(lies(R.START, "Sf3"), null);
  assert.equal(lies("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "0-0-0"), "e1c1");
  assert.equal(lies("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1", "Nd2"), null);
  assert.equal(lies("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1", "Nbd2"), "b1d2");
  assert.equal(lies("1r5k/P7/8/8/8/8/8/4K3 w - - 0 1", "axb8=Q+"), "a7b8q");
  assert.equal(lies("1r5k/P7/8/8/8/8/8/4K3 w - - 0 1", "a8=R"), "a7a8r");
});

test("san und ausSan passen für alle Züge zusammen", () => {
  for (const fen of [
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "1k6/8/8/8/4Q2Q/8/8/K6Q w - - 0 1",
  ]) {
    const s = R.ausFen(fen);
    for (const z of R.legaleZuege(s)) {
      const zurueck = N.ausSan(s, N.san(s, z, "en"));
      assert.equal(zurueck && R.uci(zurueck), R.uci(z), N.san(s, z, "en"));
    }
  }
});

test("linie", () => {
  const s = R.ausFen(R.START);
  assert.equal(N.linie(s, ["e2e4", "e7e5", "g1f3"], "de"), "1. e4 e5 2. Sf3");
  const b = R.ziehe(s, R.ausUci(s, "e2e4"));
  assert.equal(N.linie(b, ["e7e5", "g1f3"], "en"), "1... e5 2. Nf3");
  assert.equal(N.linie(s, ["e2e4", "e2e4"], "en"), "1. e4");
});

test("PGN", () => {
  const text = N.pgn({ startFen: R.START, zuege: ["f2f3", "e7e5", "g2g4", "d8h4"], weiss: "Ich", schwarz: 'Stufe "3"', ergebnis: "0-1", datum: "2026-12-27" });
  assert.equal(text, '[Event "?"]\n[Site "?"]\n[Date "2026.12.27"]\n[Round "?"]\n[White "Ich"]\n[Black "Stufe \\"3\\""]\n[Result "0-1"]\n\n1. f3 e5 2. g4 Qh4# 0-1\n');
});

test("PGN: eigene Startstellung und Umbruch", () => {
  const fen = "4k3/8/8/8/8/8/8/R3K3 b - - 0 7";
  const mit = N.pgn({ startFen: fen, zuege: ["e8d7"] });
  assert.ok(mit.includes('[SetUp "1"]\n[FEN "' + fen + '"]\n'));
  assert.ok(mit.includes('[Date "????.??.??"]'));
  assert.ok(mit.endsWith("\n\n7... Kd7 *\n"));

  const lang = N.pgn({ startFen: R.START, zuege: [].concat(...Array(20).fill(["g1f3", "g8f6", "f3g1", "f6g8"])) });
  const zeilen = lang.split("\n\n")[1].trimEnd().split("\n");
  assert.ok(zeilen.length > 3);
  for (const z of zeilen) assert.ok(z.length < 80 && z.length > 60 || z === zeilen[zeilen.length - 1], z);
  assert.ok(!lang.includes("SetUp"));
});
