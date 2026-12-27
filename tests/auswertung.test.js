"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const { lade } = require("./lade.js");
const Regeln = lade("regeln");
const Notation = lade("notation");
const A = lade("auswertung");

// Objekte aus der anderen JavaScript-Welt vergleichbar machen
const rein = x => JSON.parse(JSON.stringify(x));
const stellungen = zuege => Regeln.spieleNach(Regeln.START, zuege).stellungen;

// Schäfermatt; 3... Sf6 ist der Patzer
const ZUEGE = ["e2e4", "e7e5", "f1c4", "b8c6", "d1h5", "g8f6", "h5f7"];
const EINTRAEGE = [
    [30, "e2e4 e7e5", [["d2d4", 28], ["g1f3", 25]]],
    [30, "e7e5", []],
    [35, "g1f3", []],
    [25, "g8f6", []],
    [30, "g7g6", []],
    [0, "g7g6 h5f3", [["d8e7", 20], ["d8f6", 200]]],
    ["m1", "h5f7", [["h5e2", -40]]],
    ["w", "", []]
];
const PARTIE = { nr: 500, farbe: "b", zuege: ZUEGE };

test("Werte hin und zurück", () => {
    for (const w of [0, -250, "m3", "m-2", "w", "b"]) assert.strictEqual(A.wert(A.bewertung(w)), w);
    assert.deepStrictEqual(rein(A.eintrag({ linien: [
        { bew: { cp: 12, matt: null }, zuege: "a b c d e f g h i j".split(" ") },
        { bew: { cp: null, matt: -4 }, zuege: ["x", "y"] }
    ] })), [12, "a b c d e f g h", [["x", "m-4"]]]);
});

test("Bericht zum Schäfermatt", () => {
    const b = rein(A.bericht(ZUEGE, stellungen(ZUEGE), EINTRAEGE));
    assert.deepStrictEqual(b.urteile, ["", "", "", "", "", "patzer", ""]);
    assert.deepStrictEqual(b.fehler, [{ halbzug: 6, farbe: "b", urteil: "patzer" }]);
    assert.deepStrictEqual(b.anzahl.b, { patzer: 1, fehler: 0, ungenau: 0 });
    assert.ok(b.genauigkeit.w > 95 && b.genauigkeit.b < 75, JSON.stringify(b.genauigkeit));
});

test("Karten nur für eigene Fehler, gute Züge höchstens 5 Punkte schlechter", () => {
    const s = stellungen(ZUEGE);
    const b = A.bericht(ZUEGE, s, EINTRAEGE);
    const [k, mehr] = rein(A.karten(PARTIE, s, EINTRAEGE, b));
    assert.strictEqual(mehr, undefined);
    assert.strictEqual(k.id, "p500-6");
    assert.strictEqual(k.fen, Regeln.zuFen(s[5]));
    assert.deepStrictEqual(k.gut, ["g7g6", "d8e7"]);    // d8f6 ist zu viel schlechter
    assert.deepStrictEqual(k.linie, ["g7g6", "h5f3"]);
    assert.strictEqual(k.letzter, "d1h5");
    assert.strictEqual(A.karten(Object.assign({}, PARTIE, { farbe: "w" }), s, EINTRAEGE, b).length, 0);
    assert.strictEqual(A.karten(Object.assign({}, PARTIE, { farbe: "w", stufe: 0 }), s, EINTRAEGE, b).length, 1);   // zu zweit
});

test("Zwischenstand: nur passende und heile Einträge", () => {
    const zuege = ZUEGE.join(" ");
    assert.strictEqual(A.gespeichert(null, ZUEGE).length, 0);
    assert.strictEqual(A.gespeichert({ zuege: "e2e4", stellungen: EINTRAEGE }, ZUEGE).length, 0);
    assert.strictEqual(A.gespeichert({ zuege: zuege, stellungen: EINTRAEGE }, ZUEGE).length, 8);
    const kaputt = EINTRAEGE.slice(0, 3).concat([["x", "", []]], EINTRAEGE.slice(4));
    assert.strictEqual(A.gespeichert({ zuege: zuege, stellungen: kaputt }, ZUEGE).length, 3);
});

test("Eröffnung: die letzte bekannte Stellung zählt", () => {
    const text = fs.readFileSync(path.join(__dirname, "..", "app", "daten", "eroeffnungen.txt"), "utf8");
    const e = A.eroeffnung(text, stellungen(["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "h2h3", "h7h6"]));
    assert.ok(/^C[67]/.test(e.eco) && e.name === "Spanische Partie", JSON.stringify(e));
    assert.strictEqual(A.eroeffnung(text, stellungen([])), null);
    assert.strictEqual(A.eroeffnung("", stellungen(ZUEGE)), null);
});

test("Bewertung als Text", () => {
    assert.deepStrictEqual([130, -40, 0, -4, "m3", "m-2", "w", "b"].map(A.bewertungText),
        ["+1,3", "-0,4", "0,0", "0,0", "#3", "#-2", "1-0", "0-1"]);
});

test("150 Züge: Größe des Speichers", () => {
    const z = [];
    for (let i = 0; i < 301; i++)
        z.push([-1234, "g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1 f6g8", [["b1c3", -1234], ["e2e4", -1234]]]);
    assert.ok(JSON.stringify(z).length < 30000, String(JSON.stringify(z).length));
});
