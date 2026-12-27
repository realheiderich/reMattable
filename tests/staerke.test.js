"use strict";
const test = require("node:test");
const assert = require("node:assert");
const lade = require("./lade.js").lade;
const S = lade("staerke");
const R = lade("regeln");

// fester Zufall
function wuerfel(samen) {
  return () => (samen = (samen * 48271) % 2147483647) / 2147483647;
}
// Linien über alle legalen Züge; cp aus Sicht des Ziehenden vorgegeben
function linien(s, cpJe) {
  const w = s.amZug === "w" ? 1 : -1;
  return Array.from(R.legaleZuege(s), z => {
    const t = R.uci(z);
    const v = cpJe(t);
    return { bew: typeof v === "object" ? { cp: null, matt: w * v.matt } : { cp: w * v, matt: null }, zuege: [t] };
  });
}
function zaehle(s, l, stufe, n, passt) {
  const z = wuerfel(stufe * 7919 + 1);
  let k = 0;
  for (let i = 0; i < n; i++) if (passt(S.waehle(l, stufe, z, s))) k++;
  return k / n;
}
// ein bester Zug, einige ordentliche, der Rest unterschiedlich schlecht
function gemischt(s) {
  const z = Array.from(R.legaleZuege(s), R.uci);
  return linien(s, t => [30, 10, 0, -20, -80, -150, -250, -400, -700][z.indexOf(t) % 9]);
}

test("zwölf Stufen", () => {
  assert.equal(S.STUFEN.length, 12);
  assert.deepEqual(Array.from(S.STUFEN.slice(5, 11), x => x.elo), [1320, 1500, 1700, 1900, 2200, 2600]);
});

test("Verlustgrenze wird nie überschritten, Verlust sinkt mit der Stufe", () => {
  const s = R.ausFen(R.START);
  const l = gemischt(s);
  const B = lade("bewertung");
  const win = {};
  for (const x of l) win[x.zuege[0]] = B.gewinn(x.bew);
  const best = Math.max(...Object.values(win));
  let vorher = Infinity;
  for (let stufe = 1; stufe <= 5; stufe++) {
    const z = wuerfel(stufe);
    let summe = 0;
    for (let i = 0; i < 2000; i++) {
      const v = best - win[S.waehle(l, stufe, z, s)];
      assert.ok(v <= S.STUFEN[stufe - 1].maxVerlust + 1e-9);
      summe += v;
    }
    assert.ok(summe < vorher, `Stufe ${stufe}: ${summe / 2000}`);
    vorher = summe;
  }
});

test("Matt in 1 wird mit der Stufe öfter gesehen, auch als Schwarz", () => {
  const s = R.ausFen("4r1k1/8/8/8/8/8/5PPP/6K1 b - - 0 1");
  const l = linien(s, t => t === "e8e1" ? { matt: 1 } : 400);
  let vorher = 0;
  for (let stufe = 1; stufe <= 5; stufe++) {
    const a = zaehle(s, l, stufe, 2000, z => z === "e8e1");
    assert.ok(Math.abs(a - S.STUFEN[stufe - 1].matt1) < 0.05, `Stufe ${stufe}: ${a}`);
    assert.ok(a > vorher);
    vorher = a;
  }
});

test("Dame einstellen auf Stufe 3–5 fast nie, auch auf gewonnener Stellung", () => {
  const s = R.ausFen("4k3/8/2p5/8/8/8/3Q4/R3K3 w - - 0 1");
  const hin = t => t === "d2d5" || t === "d2d7"; // von c6-Bauer bzw. König geschlagen
  for (const [gut, schlecht] of [[50, -800], [1600, 500]]) {
    const l = linien(s, t => hin(t) ? schlecht : gut);
    for (let stufe = 3; stufe <= 5; stufe++)
      assert.ok(zaehle(s, l, stufe, 800, hin) < 0.02, `Stufe ${stufe}`);
  }
  assert.ok(zaehle(s, linien(s, t => hin(t) ? -800 : 50), 1, 800, hin) > 0.02, "Stufe 1 darf");
});

test("Damentausch gilt nicht als Einstellen; nur ein Zug", () => {
  const s = R.ausFen("3qk3/8/8/8/8/8/8/3QK3 w - - 0 1");
  const l = linien(s, () => 0);
  assert.ok(zaehle(s, l, 5, 800, z => z === "d1d8") > 0.02);
  assert.equal(S.waehle([l[0]], 3, wuerfel(1), s), l[0].zuege[0]);
  assert.equal(S.waehle([], 3, wuerfel(1), s), null);
});

test("Rückzug heißt Richtung eigene Grundreihe, nicht seitwärts", () => {
  const zieht = (fen, uci) => {
    const s = R.ausFen(fen);
    return S.anziehung(s, R.ausUci(s, uci));
  };
  const w = "4k3/8/8/8/3R4/8/8/4K3 w - - 0 1", b = "4k3/8/8/3r4/8/8/8/4K3 b - - 0 1";
  assert.equal(zieht(w, "d4a4"), zieht(w, "d4h4"));
  assert.equal(zieht(b, "d5a5"), zieht(b, "d5h5"));
  assert.ok(zieht(w, "d4d2") < zieht(w, "d4d7"));
  assert.ok(zieht(b, "d5d7") < zieht(b, "d5d2"));
});
