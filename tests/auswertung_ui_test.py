"""Auswertung und Partienliste mit echtem Hintergrundprogramm und Stockfish: .werkzeuge/venv/bin/python tests/auswertung_ui_test.py
Mit SCHACH_FOTOS=ordner entstehen Bildschirmfotos."""
import json
import os
import subprocess
import unittest
from pathlib import Path

from oberflaeche_test import START, WURZEL, Basis

SCHAEFERMATT = "e2e4 e7e5 f1c4 b8c6 d1h5 g8f6 h5f7".split()

# 300 Halbzüge, zufällig, aber legal und ohne vorzeitiges Ende
LANG = """
const { lade } = require("./tests/lade.js");
const R = lade("regeln");
let x = 7;
const zufall = () => (x = x * 48271 % 2147483647) / 2147483647;
let st, z;
do {
  st = [R.ausFen(R.START)]; z = [];
  while (z.length < 300) {
    const s = st[st.length - 1];
    const frei = R.legaleZuege(s).filter(m => !R.lage(st.concat([R.ziehe(s, m)])).ende);
    if (!frei.length) break;
    // selten schlagen, damit lange Figuren bleiben
    const still = frei.filter(m => !m.schlag && m.figur.toLowerCase() !== "p");
    const wahl = still.length && zufall() < 0.9 ? still : frei;
    const m = wahl[Math.floor(zufall() * wahl.length)];
    z.push(R.uci(m)); st.push(R.ziehe(s, m));
  }
} while (z.length < 300);
console.log(z.join(" "));
"""


class Auswerten(Basis):
    erlaubt = ("No such file", "/gibt/es/nicht")

    def archiv(self, *partien):
        (self.daten / "partien").write_text("".join(json.dumps(p) + "\n" for p in partien))

    def eintrag(self, nr=1000, zuege=SCHAEFERMATT, farbe="b", ergebnis="1-0", grund="matt"):
        return dict(fassung=1, nr=nr, stufe=3, farbe=farbe, ruecknahme=False, startFen=START,
                    zuege=list(zuege), ergebnis=ergebnis, grund=grund)

    def foto(self, name):
        ziel = os.environ.get("SCHACH_FOTOS")
        if ziel:
            self.v.foto(Path(ziel) / (name + ".png"))

    def oeffne_auswertung(self, nr=1000, sekunden=60, warten=True):
        v = self.v
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche(f"partie-{nr}"), was="Partie in der Liste")
        v.tippe(f"partie-{nr}")
        if warten:
            v.warte_bis(lambda: v.suche("ansehen"), sekunden, "Auswertung fertig")
        return v

    def stelle(self, feld):
        return self.v.suche("feld-" + feld).property("figur")

    def test_schaefermatt(self):
        self.archiv(self.eintrag())
        self.oeffne()
        v = self.oeffne_auswertung()
        v.warte_bis(lambda: v.text("eroeffnung"), was="Eröffnung")
        self.assertIn("C", v.text("eroeffnung"))
        self.assertEqual(v.text("angabe"), "Verloren")
        self.foto("uebersicht")
        self.assertIsNotNone(v.suche("fehler-6"))
        self.assertIsNone(v.suche("fehler-7"))
        self.assertIsNone(v.suche("weitere"))

        v.tippe("fehler-6")
        self.assertEqual(v.text("titel"), "3... Sf6??")
        self.assertTrue(v.text("urteil").startswith("Patzer · besser 3... "), v.text("urteil"))
        self.assertTrue(v.text("linie").startswith("3... "))
        self.assertEqual((self.stelle("g8"), self.stelle("f6")), ("n", ""))     # Stellung davor
        beste = v.js("zustand.stand.karten.length")
        self.assertEqual(beste, 0)
        self.foto("fehler-besser")
        v.tippe("umschalten")
        self.assertEqual((self.stelle("g8"), self.stelle("f6")), ("", "n"))
        self.assertEqual(v.text("angabe"), "#1")
        self.foto("fehler-gespielt")

        v.tippe("naechster-zug")
        self.assertEqual((v.text("titel"), v.text("angabe")), ("4. Dxf7#", "1-0"))
        self.assertIsNone(v.suche("naechster-zug"))      # Ende
        self.assertIsNone(v.suche("urteil"))
        self.foto("ende")
        for _ in range(7):
            v.tippe("vor-zug")
        self.assertEqual(v.text("titel"), "Anfang")
        self.assertIsNone(v.suche("vor-zug"))            # Anfang
        self.assertEqual(self.stelle("e2"), "P")
        v.tippe("zurueck")

        v.tippe("fehler-ueben")
        self.assertEqual(v.text("fehler-ueben"), "Gemerkt")
        v.tippe("fehler-ueben")
        v.warte(0.3)
        karten = self.lies("stand")["karten"]
        self.assertEqual([k["id"] for k in karten], ["p1000-6"])
        self.assertIn("g7g6", karten[0]["gut"])
        self.assertNotIn("g8f6", karten[0]["gut"])
        self.assertEqual(karten[0]["letzter"], "d1h5")

        gespeichert = self.lies("auswertung-1000")
        self.assertEqual(len(gespeichert["stellungen"]), 8)
        self.assertEqual(gespeichert["stellungen"][7][0], "w")
        # zurück und noch einmal: aus dem Speicher
        v.tippe("zurueck")
        v.tippe("partie-1000")
        v.warte_bis(lambda: v.suche("ansehen"), 3, "gespeicherte Auswertung")
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("partie-1000"))

    def test_direkt_nach_der_partie(self):
        self.partie(SCHAEFERMATT[:-1])
        v = self.weiter()
        self.ziehe("h5", "f7")
        v.tippe("auswerten")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung fertig")
        self.assertIsNone(v.suche("fehler-ueben"))      # Weiß hat keinen Fehler gemacht
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("auswerten"))

    def test_ohne_zuege(self):
        self.archiv(self.eintrag(zuege=[], ergebnis="0-1", grund="aufgabe", farbe="w"))
        self.oeffne()
        v = self.oeffne_auswertung()
        self.assertEqual(v.text("genauigkeit-du"), "–")
        v.tippe("ansehen")
        self.assertIsNone(v.suche("vor-zug"))
        self.assertIsNone(v.suche("naechster-zug"))

    def test_lange_partie_unterbrechen_und_fortsetzen(self):
        zuege = subprocess.run(["node", "-e", LANG], cwd=WURZEL, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(len(zuege), 300)
        self.archiv(self.eintrag(zuege=zuege, farbe="w", ergebnis="*", grund="abgebrochen"))
        self.oeffne()
        v = self.oeffne_auswertung(warten=False)
        v.warte_bis(lambda: v.suche("balken-stand") and v.suche("balken-stand").width() > 858 * 15 / 301, 60, "15 Stellungen")
        self.foto("rechnet")
        v.tippe("zurueck")
        v.warte(0.3)
        halb = len(self.lies("auswertung-1000")["stellungen"])
        self.assertGreaterEqual(halb, 15)
        self.assertLess(halb, 301)
        v.tippe("partie-1000")
        v.warte_bis(lambda: v.suche("balken-stand"), was="Balken")
        self.assertGreaterEqual(v.suche("balken-stand").width(), 858 * halb / 301 - 1)
        v.warte_bis(lambda: v.suche("ansehen"), 400, "Auswertung fertig")
        v.warte(0.3)
        groesse = (self.daten / "auswertung-1000").stat().st_size
        print("Speicher für 300 Halbzüge:", groesse, "Bytes")
        self.assertLess(groesse, 40000)
        self.foto("lang-uebersicht")
        self.assertIsNotNone(v.suche("weitere"))
        erste = v.js("zustand.stand.karten.length")
        self.assertEqual(erste, 0)
        v.tippe("weitere")
        self.foto("lang-blatt2")
        v.tippe("ansehen")
        for _ in range(3):
            v.tippe("naechster-zug")
        self.assertTrue(v.text("titel").startswith("2. "), v.text("titel"))
        v.tippe("zurueck")
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("partie-1000"))

    def test_ohne_schachprogramm(self):
        self.archiv(self.eintrag())
        self.oeffne(engine="/gibt/es/nicht")
        v = self.oeffne_auswertung(warten=False)
        v.warte_bis(lambda: v.suche("meldung"), 30, "Meldung")
        self.assertIsNone(v.suche("wartet"))
        self.assertIsNone(v.suche("ansehen"))
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("partie-1000"))

    def test_leeres_archiv(self):
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("leer"), was="leere Liste")
        self.assertIsNone(v.suche("aeltere"))
        self.assertIsNone(v.suche("neuere"))
        self.foto("leer")
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("start-spielen"))

    def test_liste_blaettern(self):
        self.archiv(*[self.eintrag(nr=1798000000 + i * 90000) for i in range(19)])
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("aeltere"), was="Liste")
        neueste, aelteste = f"partie-{1798000000 + 18 * 90000}", "partie-1798000000"
        self.assertIsNotNone(v.suche(neueste))
        self.assertIsNone(v.suche("neuere"))
        self.foto("partien")
        v.tippe("aeltere")
        v.tippe("aeltere")
        self.assertIsNone(v.suche("aeltere"))
        self.assertEqual(v.text("angabe"), "3/3")
        self.assertIsNotNone(v.suche(aelteste))
        v.tippe(aelteste)
        v.tippe("zurueck")                      # mitten in der Auswertung
        self.assertEqual(v.text("angabe"), "3/3")  # Blatt gemerkt


if __name__ == "__main__":
    unittest.main(defaultTest=None)
