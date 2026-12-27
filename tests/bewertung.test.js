"use strict";
const test = require("node:test");
const assert = require("node:assert");
const B = require("./lade.js").lade("bewertung");

const cp = x => ({ cp: x, matt: null });
const matt = (n, sieger) => ({ cp: null, matt: n, sieger });
const nah = (a, b, d = 0.01) => assert.ok(Math.abs(a - b) < d, `${a} != ${b}`);

test("c und gewinn", () => {
  assert.equal(B.c(0), 0);
  nah(B.c(100), 0.1820, 0.001);
  assert.equal(B.gewinn(cp(0)), 50);
  assert.equal(B.gewinn(cp(5000)), B.gewinn(cp(1000)));
  assert.equal(B.gewinn(matt(3)), B.gewinn(cp(1000)));
  assert.equal(B.gewinn(matt(-1)), B.gewinn(cp(-1000)));
  assert.equal(B.gewinn(matt(0, "b")), B.gewinn(cp(-1000)));
});

test("urteil nach Verlust, aus Sicht des Ziehenden", () => {
  assert.equal(B.urteil(cp(0), cp(-40), "w"), "");
  assert.equal(B.urteil(cp(0), cp(-60), "w"), "ungenau");
  assert.equal(B.urteil(cp(0), cp(-120), "w"), "fehler");
  assert.equal(B.urteil(cp(0), cp(-200), "w"), "patzer");
  assert.equal(B.urteil(cp(0), cp(200), "w"), "");
  assert.equal(B.urteil(cp(0), cp(200), "b"), "patzer");
  assert.equal(B.urteil(cp(0), cp(-200), "w", true), "");
  assert.equal(B.urteil(cp(2000), cp(1500), "w"), "");
});

test("urteil bei Matt", () => {
  assert.equal(B.urteil(cp(-1200), matt(-3), "w"), "ungenau");
  assert.equal(B.urteil(cp(-800), matt(-3), "w"), "fehler");
  assert.equal(B.urteil(cp(0), matt(-3), "w"), "patzer");
  assert.equal(B.urteil(cp(0), matt(3), "b"), "patzer");
  assert.equal(B.urteil(matt(2), cp(1200), "w"), "ungenau");
  assert.equal(B.urteil(matt(2), cp(800), "w"), "fehler");
  assert.equal(B.urteil(matt(2), cp(100), "w"), "patzer");
  assert.equal(B.urteil(matt(-2), cp(-800), "b"), "fehler");
  assert.equal(B.urteil(matt(2), matt(-2), "w"), "patzer");
  assert.equal(B.urteil(matt(2), matt(5), "w"), "");
  assert.equal(B.urteil(matt(1), matt(0, "w"), "w"), "");
  assert.equal(B.urteil(matt(-2), cp(-300), "w"), "");
  assert.equal(B.urteil(cp(300), matt(4), "w"), "");
});

test("zugGenauigkeit", () => {
  assert.equal(B.zugGenauigkeit(50, 50), 100);
  assert.equal(B.zugGenauigkeit(50, 80), 100);
  nah(B.zugGenauigkeit(50, 40), 103.1668100711649 * Math.exp(-0.4354415386753951) - 2.166924740191411);
  assert.equal(B.zugGenauigkeit(100, 0), 0);
});

test("partieGenauigkeit", () => {
  assert.equal(B.partieGenauigkeit([cp(0)], "w"), null);
  assert.equal(B.partieGenauigkeit([cp(0), cp(0)], "b"), null);
  assert.equal(B.partieGenauigkeit([cp(0), cp(0)], "b", "b"), 100);
  assert.equal(B.partieGenauigkeit(Array(41).fill(cp(20)), "w"), 100);

  // Ein Zug: Mittel aus demselben Wert
  const w = B.gewinn(cp(-200));
  nah(B.partieGenauigkeit([cp(0), cp(-200)], "w"), B.zugGenauigkeit(50, w));

  // Ein Patzer unter guten Zügen drückt nur die eigene Seite; lange Partie mit breitem Fenster
  const liste = Array(101).fill(cp(0));
  for (let i = 51; i < 101; i++) liste[i] = cp(-400);
  assert.ok(B.partieGenauigkeit(liste, "w") < 95);
  nah(B.partieGenauigkeit(liste, "b"), 100);
});
