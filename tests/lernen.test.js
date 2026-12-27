"use strict";
const test = require("node:test");
const assert = require("node:assert");
const L = require("./lade.js").lade("lernen");

const rein = x => JSON.parse(JSON.stringify(x));
const zeit = (j, m, t, h = 12) => new Date(j, m - 1, t, h).getTime();

test("Aufgabenwertung", () => {
  assert.deepEqual(rein(L.neueWertung()), { wert: 800, zahl: 0 });
  assert.equal(L.neueWertung(1200).wert, 1200);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 0 }, 800, true).wert, 830);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 19 }, 800, false).wert, 770);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 20 }, 800, true).wert, 816);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 100 }, 800, true).wert, 808);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 0 }, 1200, true).wert, 855);
  assert.equal(L.werteAufgabe({ wert: 800, zahl: 4 }, 800, true).zahl, 5);
});

test("Wiederholung nach Kalendertagen", () => {
  let k = L.neueKarte("a", zeit(2026, 1, 1, 23));
  assert.equal(k.faellig, zeit(2026, 1, 2, 0));
  assert.equal(L.faellige([k], zeit(2026, 1, 1, 23)).length, 0);
  assert.equal(L.faellige([k], zeit(2026, 1, 2, 0)).length, 1);

  let jetzt = zeit(2026, 3, 1); // über die Zeitumstellung
  for (const tage of [3, 7, 16, 35, 90]) {
    k = L.beantwortet(k, true, jetzt);
    assert.equal(k.faellig, new Date(2026, new Date(jetzt).getMonth(), new Date(jetzt).getDate() + tage).getTime());
    jetzt = k.faellig;
  }
  assert.equal(L.beantwortet(k, false, jetzt).stufe, 0);
  assert.equal(L.beantwortet(k, false, jetzt).faellig, L.neueKarte("a", jetzt).faellig);
  const fertig = L.beantwortet(k, true, jetzt);
  assert.equal(fertig.gelernt, true);
  assert.equal(L.faellige([fertig], jetzt + 1e11).length, 0);
});

test("fällig um Mitternacht, auch an den Tagen der Zeitumstellung", () => {
  for (const [monat, tag] of [[3, 28], [3, 29], [10, 24], [10, 25]])
    for (const stunde of [0, 1, 12, 23]) {
      const jetzt = zeit(2026, monat, tag, stunde);
      assert.equal(L.neueKarte("a", jetzt).faellig, zeit(2026, monat, tag + 1, 0));
      assert.equal(L.beantwortet({ id: "a", stufe: 0 }, true, jetzt).faellig, zeit(2026, monat, tag + 3, 0));
    }
});

test("Themen gleitend und Schwächen", () => {
  let t = {};
  for (let i = 0; i < 20; i++) t = L.themaBeantwortet(t, ["gabel"], false);
  for (let i = 0; i < 15; i++) t = L.themaBeantwortet(t, ["gabel"], true);
  assert.deepEqual([t.gabel.richtig, t.gabel.falsch], [15, 5]);
  for (let i = 0; i < 8; i++) t = L.themaBeantwortet(t, ["spiess", "rein"], i < 2);
  for (let i = 0; i < 7; i++) t = L.themaBeantwortet(t, ["selten"], false);
  for (let i = 0; i < 9; i++) t = L.themaBeantwortet(t, ["sicher"], true);
  assert.deepEqual(rein(L.schwaechen(t)), ["spiess", "rein", "gabel"]);
});

test("nächste Aufgabe", () => {
  const liste = [{ id: "a", wertung: 750 }, { id: "b", wertung: 880 }, { id: "c", wertung: 1300 }];
  const w = { wert: 800, zahl: 0 };
  assert.equal(L.naechste(liste, w, [], () => 0).id, "a");
  assert.equal(L.naechste(liste, w, [], () => 0.999).id, "b");
  assert.equal(L.naechste(liste, w, ["a"], () => 0).id, "b");
  assert.equal(L.naechste(liste, w, ["a", "b"], () => 0).id, "c");
  assert.equal(L.naechste(liste, w, ["a", "b", "c"], () => 0).id, "a");
  assert.equal(L.naechste([], w, [], () => 0), null);
});
