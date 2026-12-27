"use strict";
const test = require("node:test");
const assert = require("node:assert");
const { lade } = require("./lade.js");
const U = lade("uhr");
const rein = x => JSON.parse(JSON.stringify(x));

test("Neue Uhr", () => {
    assert.strictEqual(U.neu(0, 10), null);
    assert.deepStrictEqual(rein(U.neu(10, 5)), { w: 600000, b: 600000, bonus: 5000 });
    assert.deepStrictEqual(rein(U.neu(5)), { w: 300000, b: 300000, bonus: 0 });
});

test("Gespeicherte Uhr", () => {
    for (const u of [null, undefined, { w: 0, b: 5, bonus: 0 }]) assert.ok(U.gueltig(u));
    for (const u of [{}, "x", { w: -1, b: 1, bonus: 0 }, { w: "1", b: 1, bonus: 0 }, { w: 1, b: 1 }]) assert.ok(!U.gueltig(u));
});

test("Anzeige", () => {
    const soll = [[600000, "10:00"], [599999, "10:00"], [3600000, "1:00:00"], [3599000, "59:59"], [3725000, "1:02:05"],
        [60000, "1:00"], [59001, "1:00"], [59000, "0:59"], [1, "0:01"], [0, "0:00"], [-50, "0:00"]];
    for (const [ms, text] of soll) assert.strictEqual(U.text(ms, false), text, String(ms));
    // laufend: über einer Minute nur in Zehnerschritten, nie weniger als wirklich übrig ist
    for (const [ms, text] of [[599999, "10:00"], [590000, "9:50"], [589999, "9:50"], [60001, "1:10"], [60000, "1:00"], [7001, "0:08"]])
        assert.strictEqual(U.text(ms, true), text, String(ms));
});

test("Die Anzeige springt genau dann, wenn der Takt kommt", () => {
    let rest = 125300, letzte = U.text(rest, true), takte = 0;
    while (rest > 0) {
        const d = U.bisSprung(rest);
        assert.ok(d > 0 && d <= 10000 && d < U.LUECKE);
        assert.strictEqual(U.text(rest - d + 1, true), letzte);
        rest -= d;
        takte++;
        assert.notStrictEqual(U.text(rest, true), letzte);
        letzte = U.text(rest, true);
    }
    assert.strictEqual(rest, 0);
    assert.strictEqual(takte, 7 + 60);
});

test("Schlaf und verstellte Geräteuhr zählen nicht", () => {
    assert.strictEqual(U.vergangen(1000, 11050), 10050);
    assert.strictEqual(U.vergangen(1000, 1000 + 3600000), 0);
    assert.strictEqual(U.vergangen(5000, 1000), 0);
});
