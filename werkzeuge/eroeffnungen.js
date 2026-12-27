// Erzeugt app/daten/eroeffnungen.txt aus den TSV-Dateien von lichess-org/chess-openings (CC0).
// Aufruf: node werkzeuge/eroeffnungen.js <ordner mit a.tsv … e.tsv>
// Zeile: Stellungsschlüssel;ECO;Name – so werden auch Zugumstellungen erkannt.
"use strict";
const fs = require("fs");
const path = require("path");
const { lade } = require("../tests/lade.js");
const Regeln = lade("regeln");
const Notation = lade("notation");

const DEUTSCH = {
  "Sicilian Defense": "Sizilianische Verteidigung", "Ruy Lopez": "Spanische Partie", "French Defense": "Französische Verteidigung",
  "Queen's Gambit": "Damengambit", "Queen's Gambit Declined": "Abgelehntes Damengambit", "Queen's Gambit Accepted": "Angenommenes Damengambit",
  "Italian Game": "Italienische Partie", "English Opening": "Englische Eröffnung", "King's Gambit": "Königsgambit",
  "King's Gambit Accepted": "Angenommenes Königsgambit", "King's Gambit Declined": "Abgelehntes Königsgambit",
  "King's Indian Defense": "Königsindische Verteidigung", "Caro-Kann Defense": "Caro-Kann-Verteidigung",
  "Nimzo-Indian Defense": "Nimzowitsch-Indische Verteidigung", "Queen's Pawn Game": "Damenbauernspiel", "Queen's Pawn": "Damenbauernspiel",
  "Semi-Slav Defense": "Halbslawische Verteidigung", "Semi-Slav Defense Accepted": "Halbslawische Verteidigung", "Dutch Defense": "Holländische Verteidigung",
  "Benoni Defense": "Benoni-Verteidigung", "Grünfeld Defense": "Grünfeld-Verteidigung", "Queen's Indian Defense": "Damenindische Verteidigung",
  "Alekhine Defense": "Aljechin-Verteidigung", "Indian Defense": "Indische Verteidigung", "Scotch Game": "Schottische Partie",
  "Slav Defense": "Slawische Verteidigung", "Petrov's Defense": "Russische Verteidigung", "Four Knights Game": "Vierspringerspiel",
  "Zukertort Opening": "Zukertort-Eröffnung", "Scandinavian Defense": "Skandinavische Verteidigung", "Philidor Defense": "Philidor-Verteidigung",
  "Réti Opening": "Réti-Eröffnung", "Nimzowitsch Defense": "Nimzowitsch-Verteidigung", "Bishop's Opening": "Läuferspiel", "Vienna Game": "Wiener Partie",
  "Vienna Gambit": "Wiener Gambit", "Modern Defense": "Moderne Verteidigung", "King's Pawn Game": "Königsbauernspiel", "King's Pawn Opening": "Königsbauernspiel",
  "Van Geet Opening": "Van-Geet-Eröffnung", "Pterodactyl Defense": "Pterodactylus-Verteidigung", "Catalan Opening": "Katalanische Eröffnung",
  "Bird Opening": "Bird-Eröffnung", "Pirc Defense": "Pirc-Verteidigung", "Tarrasch Defense": "Tarrasch-Verteidigung", "Polish Opening": "Orang-Utan-Eröffnung",
  "Neo-Grünfeld Defense": "Neo-Grünfeld-Verteidigung", "Bogo-Indian Defense": "Bogoljubow-Indische Verteidigung", "Grob Opening": "Grobs Angriff",
  "Hungarian Opening": "Ungarische Eröffnung", "King's Indian Attack": "Königsindischer Angriff", "Nimzo-Larsen Attack": "Larsen-Eröffnung",
  "Center Game": "Mittelgambit", "Center Game Accepted": "Mittelgambit", "Blackmar-Diemer Gambit": "Blackmar-Diemer-Gambit",
  "Blackmar-Diemer Gambit Accepted": "Angenommenes Blackmar-Diemer-Gambit", "Blackmar-Diemer Gambit Declined": "Abgelehntes Blackmar-Diemer-Gambit",
  "Latvian Gambit": "Lettisches Gambit", "Latvian Gambit Accepted": "Angenommenes Lettisches Gambit", "Ponziani Opening": "Ponziani-Eröffnung",
  "Old Indian Defense": "Altindische Verteidigung", "Rat Defense": "Ratten-Verteidigung", "Trompowsky Attack": "Trompowsky-Angriff",
  "Benko Gambit": "Wolga-Gambit", "Benko Gambit Accepted": "Angenommenes Wolga-Gambit", "Benko Gambit Declined": "Abgelehntes Wolga-Gambit",
  "Kádas Opening": "Kádas-Eröffnung", "Englund Gambit": "Englund-Gambit", "Englund Gambit Declined": "Abgelehntes Englund-Gambit",
  "Owen Defense": "Owen-Verteidigung", "Richter-Veresov Attack": "Richter-Weressow-Angriff", "Ware Opening": "Ware-Eröffnung",
  "English Defense": "Englische Verteidigung", "Barnes Opening": "Barnes-Eröffnung", "Torre Attack": "Torre-Angriff", "Lion Defense": "Löwen-Verteidigung",
  "Danish Gambit": "Nordisches Gambit", "Danish Gambit Accepted": "Angenommenes Nordisches Gambit", "Danish Gambit Declined": "Abgelehntes Nordisches Gambit",
  "Three Knights Opening": "Dreispringerspiel", "Rubinstein Opening": "Rubinstein-Eröffnung", "Van't Kruijs Opening": "Van-’t-Kruijs-Eröffnung",
  "Mieses Opening": "Mieses-Eröffnung", "Sodium Attack": "Durkin-Eröffnung", "Mikenas Defense": "Mikenas-Verteidigung", "London System": "Londoner System",
  "St. George Defense": "St.-Georg-Verteidigung", "Elephant Gambit": "Elefantengambit", "Amar Opening": "Amar-Eröffnung", "Colle System": "Colle-System",
  "Portuguese Opening": "Portugiesische Eröffnung", "King's Knight Opening": "Königsspringerspiel", "Rapport-Jobava System": "Rapport-Jobava-System",
  "Blumenfeld Countergambit": "Blumenfeld-Gambit", "Blumenfeld Countergambit Accepted": "Blumenfeld-Gambit", "Anderssen's Opening": "Anderssens Eröffnung",
  "Clemenz Opening": "Clemenz-Eröffnung", "Zukertort Defense": "Zukertort-Verteidigung", "Horwitz Defense": "Horwitz-Verteidigung",
  "Slav Indian": "Slawisch-Indisch", "Pseudo Queen's Indian Defense": "Damenindische Verteidigung", "Hippopotamus Defense": "Nilpferd-Verteidigung",
  "East Indian Defense": "Ostindische Verteidigung", "Saragossa Opening": "Saragossa-Eröffnung", "Robatsch Defense": "Robatsch-Verteidigung",
  "Czech Defense": "Tschechische Verteidigung", "Yusupov-Rubinstein System": "Jussupow-Rubinstein-System",
};

// Zusätze wie ", with e3" fallen weg. Seltene Namen ohne Eintrag bleiben, nur die Gattung wird übersetzt.
function deutsch(name) {
  const kurz = name.split(":")[0].split(",")[0].trim();
  if (DEUTSCH[kurz]) return DEUTSCH[kurz];
  return kurz.replace(/ Defense$/, "-Verteidigung").replace(/ Opening$/, "-Eröffnung").replace(/ Attack$/, "-Angriff").replace(/ Gambit$/, "-Gambit");
}

const zeilen = new Map();
for (const buch of "abcde") {
  const text = fs.readFileSync(path.join(process.argv[2], buch + ".tsv"), "utf8").trim().split("\n").slice(1);
  for (const zeile of text) {
    const [eco, name, pgn] = zeile.split("\t");
    let s = Regeln.ausFen(Regeln.START);
    for (const wort of pgn.split(/\s+/)) {
      if (/^\d+\.+$/.test(wort)) continue;
      const zug = Notation.ausSan(s, wort);
      if (!zug) throw new Error(`${name}: ${wort} ist kein legaler Zug`);
      s = Regeln.ziehe(s, zug);
    }
    zeilen.set(Regeln.schluessel(s), `${eco};${deutsch(name)}`);
  }
}
const ziel = path.join(__dirname, "..", "app", "daten", "eroeffnungen.txt");
fs.writeFileSync(ziel, [...zeilen].map(([k, v]) => `${k};${v}`).join("\n") + "\n");
console.log(zeilen.size + " Stellungen");
