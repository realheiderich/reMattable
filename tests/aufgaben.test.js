"use strict";
// Prüft die ganze Aufgabensammlung mit den eigenen Regeln: Format, legale Züge, Matt am Ende von Mattaufgaben.
const { test } = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const { lade } = require("./lade.js");
const Regeln = lade("regeln");
const ORDNER = path.join(__dirname, "..", "app", "daten", "aufgaben");

test("alle Aufgaben sind spielbar", () => {
  const ids = new Set();
  for (const datei of fs.readdirSync(ORDNER)) {
    const band = parseInt(datei, 10);
    const zeilen = fs.readFileSync(path.join(ORDNER, datei), "utf8").trim().split("\n");
    assert.ok(zeilen.length >= 100, datei + " hat nur " + zeilen.length + " Aufgaben");
    for (const zeile of zeilen) {
      const [id, fen, zuege, wertung, themen] = zeile.split(";");
      assert.ok(!ids.has(id), id + " doppelt");
      ids.add(id);
      assert.ok(+wertung >= band || band === 400, id + " im falschen Band");
      const liste = zuege.split(" ");
      assert.ok(liste.length >= 2 && liste.length % 2 === 0, id + ": Zugzahl " + liste.length);
      const { stellungen, fehler } = Regeln.spieleNach(fen, liste);
      assert.strictEqual(fehler, -1, id + ": Zug " + fehler + " illegal");
      if (/\bmateIn\d\b/.test(themen)) assert.strictEqual(Regeln.lage(stellungen).ende, "matt", id + " endet nicht im Matt");
    }
  }
  console.log(ids.size + " Aufgaben geprüft");
});
