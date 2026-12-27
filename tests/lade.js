// Lädt die QML-Bibliotheken aus app/logik und app/daten in Node.
// Löst ".pragma library" und ".import "x.js" as X" so auf, wie QML es tut.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const APP = path.join(__dirname, "..", "app");
const geladen = new Map();

function ladePfad(datei) {
  if (geladen.has(datei)) return geladen.get(datei);
  const kontext = vm.createContext({ console, Math, JSON });
  geladen.set(datei, kontext);
  const zeilen = fs.readFileSync(datei, "utf8").split("\n");
  if (zeilen[0].trim() !== ".pragma library") throw new Error(datei + ": erste Zeile muss .pragma library sein");
  zeilen[0] = "";
  for (let i = 1; i < zeilen.length; i++) {
    const t = zeilen[i].trim();
    if (t === "") continue;
    const m = /^\.import\s+"([^"]+)"\s+as\s+([A-Z]\w*)$/.exec(t);
    if (!m) break;
    kontext[m[2]] = ladePfad(path.resolve(path.dirname(datei), m[1]));
    zeilen[i] = "";
  }
  vm.runInContext(zeilen.join("\n"), kontext, { filename: datei });
  return kontext;
}

exports.ladePfad = ladePfad;
exports.lade = name => ladePfad(path.join(APP, "logik", name + ".js"));
exports.ladeDaten = name => ladePfad(path.join(APP, "daten", name + ".js"));
