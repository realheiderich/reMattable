"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const zlib = require("node:zlib");
const S = require("./lade.js").lade("sicherung");

const JETZT = new Date(2026, 11, 7, 18, 30).getTime();
const INHALTE = { stand: '{"fassung":1,"titel":"Läufer – „Spieß“ 😀 \\\\ endstream"}', partie: null, partien: '{"nr":1}\n{"nr":2}\n', pgn: "[Event \"?\"]\n\n1. e4 *\n" };
const ausPdf = p => p.slice(p.indexOf(S.KENNUNG));
const gleich = (a, b) => assert.deepEqual(JSON.parse(JSON.stringify(a)), JSON.parse(JSON.stringify(b)));

test("Prüfsumme wie in zlib", () => {
  assert.equal(S.crc32("123456789"), "cbf43926");
  assert.equal(S.crc32(""), "00000000");
  for (const t of ["a", "Schach", "x".repeat(5000)]) assert.equal(parseInt(S.crc32(t), 16), zlib.crc32(t));
});

test("Hin und zurück durch das PDF, alles ASCII", () => {
  const p = S.pdf(INHALTE, JETZT);
  assert.match(p, /^[\x0a\x20-\x7e]*$/);
  gleich(S.lies(ausPdf(p)), { zeit: JETZT, inhalte: INHALTE });
});

test("Verzeichnis und Längen im PDF stimmen", () => {
  const p = S.pdf(INHALTE, JETZT);
  const xref = +/startxref\n(\d+)\n%%EOF\n$/.exec(p)[1];
  assert.ok(p.startsWith("xref\n0 8\n", xref));
  const orte = [...p.slice(xref).matchAll(/^(\d{10}) 00000 n $/gm)].map(m => +m[1]);
  assert.equal(orte.length, 7);
  orte.forEach((o, i) => assert.ok(p.startsWith(i + 1 + " 0 obj\n", o)));
  for (const nr of [5, 7]) {
    const o = p.slice(orte[nr - 1]), m = /\/Length (\d+) >>\nstream\n/.exec(o);
    assert.ok(o.startsWith("\nendstream\nendobj\n", m.index + m[0].length + +m[1]));
  }
  assert.ok(p.includes("(07.12.2026)"));
  assert.equal(S.tag(JETZT), "2026-12-07");
});

test("Beschädigtes wird abgelehnt", () => {
  const t = S.packe(INHALTE, JETZT);
  assert.ok(S.lies(t));
  assert.ok(S.lies(t + "\nendstream"));
  for (const schlecht of [null, "", "Unsinn", t.slice(0, -1), t.replace("nr", "nx"), t.replace("SICHERUNG 1", "SICHERUNG 2"), "x" + t, S.packe({ partie: "" }, JETZT)])
    assert.equal(S.lies(schlecht), null);
});
