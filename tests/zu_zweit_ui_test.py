"""Spiel zu zweit an einem Gerät: .werkzeuge/venv/bin/python tests/zu_zweit_ui_test.py
Mit BILDER=ordner entstehen Bildschirmfotos."""
import json
import os
import unittest
from pathlib import Path

from oberflaeche_test import START, Basis


class ZuZweit(Basis):
    erlaubt = ("No such file",)

    def foto(self, name):
        if os.environ.get("BILDER"):
            self.v.foto(Path(os.environ["BILDER"]) / (name + ".png"))

    def starte(self, drehen=False, ruecknahme=False):
        v = self.oeffne()
        v.tippe("start-spielen")
        v.tippe("zu-zweit")
        self.assertIsNone(v.suche("farbe-w"))
        v.tippe("drehen-" + ("an" if drehen else "aus"))
        v.tippe("ruecknahme-" + ("an" if ruecknahme else "aus"))
        self.foto("zweit-wahl")
        v.tippe("start")
        return v

    def ziehe_alle(self, text):
        for zug in text.split():
            self.ziehe(zug[:2], zug[2:4])

    def oben(self, feld):
        return self.v.suche("feld-" + feld).property("y")

    def archiv(self):
        return [json.loads(z) for z in (self.daten / "partien").read_text().splitlines()]

    def test_beide_ziehen_ohne_computer(self):
        v = self.starte()
        self.assertEqual(v.text("titel"), "Zu zweit")
        self.assertEqual(v.text("angabe"), "Weiß am Zug")
        self.ziehe("e7", "e5")          # Schwarz ist nicht dran
        self.assertEqual(self.zuege(), [])
        self.ziehe("e2", "e4")
        self.assertEqual(v.text("angabe"), "Schwarz am Zug")
        self.ziehe("d2", "d4")          # Weiß auch nicht zweimal
        v.warte(1.5)                    # der Computer zieht nicht dazwischen
        self.assertEqual(self.zuege(), ["e2e4"])
        self.assertIsNone(v.suche("wartet"))
        self.ziehe("e7", "e5")
        self.assertEqual(self.zuege(), ["e2e4", "e7e5"])
        self.assertIsNone(v.suche("zuruecknehmen"))
        self.assertLess(self.oben("e8"), self.oben("e1"))
        self.foto("zweit-partie")

    def test_matt_archiv_pgn_und_auswertung(self):
        v = self.starte()
        self.ziehe_alle("f2f3 e7e5 g2g4 d8h4")
        self.assertEqual(v.text("titel"), "Schwarz gewinnt · Matt")
        self.assertIsNone(v.suche("angabe"))
        self.foto("zweit-ende")
        v.tippe("auswerten")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung fertig")
        self.assertEqual(v.text("angabe"), "Schwarz gewinnt")
        self.foto("zweit-auswertung")
        self.assertIsNotNone(v.suche("fehler-3"))       # 2. g4??
        v.tippe("fehler-ueben")
        self.assertIn("-3", " ".join(k["id"] for k in json.loads(v.js("JSON.stringify(zustand.stand.karten)"))))
        self.schliesse()
        p, = self.archiv()
        self.assertEqual((p["stufe"], p["farbe"], p["ergebnis"], p["grund"]), (0, "w", "0-1", "matt"))
        pgn = (self.daten / "pgn").read_text()
        self.assertIn('[White "Weiß"]\n[Black "Schwarz"]\n[Result "0-1"]', pgn)
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche(f"partie-{p['nr']}"), was="Archiv")
        self.assertEqual(v.suche(f"partie-{p['nr']}").property("rechts"), "Schwarz gewinnt · 2 Züge")
        self.foto("zweit-archiv")

    def test_fehler_beider_seiten(self):
        """1. e4 e5 2. Dh5 Sc6 3. Lc4 Sf6?? 4. Dxf7#: der Patzer gehört Schwarz."""
        p = dict(fassung=1, nr=1000, stufe=0, farbe="w", ruecknahme=False, drehen=False, startFen=START,
                 zuege="e2e4 e7e5 d1h5 b8c6 f1c4 g8f6 h5f7".split(), ergebnis="1-0", grund="matt")
        (self.daten / "partien").write_text(json.dumps(p) + "\n")
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1000"), was="Archiv")
        v.tippe("partie-1000")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung fertig")
        self.assertIsNotNone(v.suche("fehler-6"))
        self.assertIsNotNone(v.suche("fehler-ueben"))

    def test_brett_dreht_sich(self):
        v = self.starte(drehen=True)
        self.assertGreater(self.oben("e2"), self.oben("e7"))
        self.ziehe("e2", "e4")
        self.assertLess(self.oben("e2"), self.oben("e7"))
        self.foto("zweit-gedreht")
        self.ziehe("e7", "e5")
        self.assertEqual(self.zuege(), ["e2e4", "e7e5"])
        self.assertGreater(self.oben("e2"), self.oben("e7"))

    def test_doppeltippen_beim_drehen(self):
        """Das zweite Tippen trifft nach dem Drehen ein anderes Feld und wählt dort nichts aus."""
        v = self.starte(drehen=True)
        self.ziehe_alle("e2e4 e7e5")
        v.tippe("feld-f1")
        v.tippe("feld-e2", doppelt=True)
        self.assertEqual(len(self.zuege()), 3)
        v.warte(0.6)
        v.tippe("feld-d7")
        v.tippe("feld-d5")
        self.assertEqual(self.zuege()[-1], "d7d5")

    def test_zug_zurueck_nimmt_einen_halbzug(self):
        v = self.starte(ruecknahme=True)
        self.assertIsNone(v.suche("zuruecknehmen"))
        self.ziehe_alle("e2e4 e7e5 g1f3")
        v.tippe("zuruecknehmen")
        self.assertEqual(self.zuege(), ["e2e4", "e7e5"])
        self.assertEqual(v.text("angabe"), "Weiß am Zug")
        v.tippe("zuruecknehmen")
        v.tippe("zuruecknehmen")
        self.assertEqual(self.zuege(), [])
        self.assertIsNone(v.suche("zuruecknehmen"))
        self.ziehe("d2", "d4")
        self.assertEqual(self.zuege(), ["d2d4"])

    def test_beenden(self):
        v = self.starte()
        self.ziehe("e2", "e4")
        v.tippe("aufgeben", doppelt=True)       # das zweite Tippen beendet nichts
        self.assertEqual(self.v.js("zustand.partie.ergebnis"), "")
        v.tippe("aufgeben")
        self.assertEqual(v.text("titel"), "Zu zweit")
        self.foto("zweit-beenden")
        self.ziehe("e7", "e5")                  # weiterziehen schließt die Rückfrage
        self.assertIsNone(v.suche("gibt-auf"))
        self.ziehe("d2", "d4")
        v.tippe("aufgeben")
        v.tippe("gibt-auf")
        self.assertEqual(v.text("titel"), "Weiß gewinnt · Aufgabe")

        v.tippe("neue-partie")                  # die Wahl ist vorbelegt
        self.assertTrue(v.suche("zu-zweit").property("gewaehlt"))
        v.tippe("start")
        self.ziehe_alle("e2e4 e7e5")
        v.tippe("aufgeben")
        v.tippe("remis-vereinbart")
        self.assertEqual(v.text("titel"), "Remis · Vereinbart")
        self.schliesse()
        self.assertEqual([(p["ergebnis"], p["grund"]) for p in self.archiv()], [("1-0", "aufgabe"), ("1/2-1/2", "vereinbart")])

    def test_beide_partien_bleiben_offen(self):
        self.partie("e2e4 e7e5 g1f3 b8c6".split(), ruecknahme=True)
        v = self.starte(drehen=True)
        self.ziehe_alle("d2d4 d7d5 c2c4")
        v.tippe("zurueck")
        self.foto("zweit-start")
        self.schliesse()

        v = self.oeffne()
        self.assertEqual(v.suche("start-weiterspielen").property("rechts"), "Stufe 6 · Zug 3")
        self.assertEqual(v.suche("start-zu-zweit").property("rechts"), "Zu zweit · Zug 2")
        v.tippe("start-zu-zweit")
        self.assertEqual((v.text("titel"), v.text("angabe")), ("Zu zweit", "Schwarz am Zug"))
        self.assertLess(self.oben("e2"), self.oben("e7"))
        self.ziehe("e7", "e6")
        v.tippe("zurueck")

        v.tippe("start-weiterspielen")
        self.assertEqual((v.text("titel"), v.suche("angabe"), v.text("aufgeben")), ("Stufe 6", None, "Aufgeben"))
        self.assertGreater(self.oben("e2"), self.oben("e7"))
        self.ziehe("f1", "b5")
        self.warte_zuege(6)             # der Computer antwortet
        v.tippe("zuruecknehmen")
        self.assertEqual(len(self.zuege()), 4)
        v.tippe("zurueck")

        v.tippe("start-zu-zweit")       # endet die eine, läuft die andere weiter
        self.assertEqual(self.zuege(), "d2d4 d7d5 c2c4 e7e6".split())
        v.tippe("aufgeben")
        v.tippe("remis-vereinbart")
        v.tippe("auswerten")
        v.tippe("zurueck")
        self.assertEqual(v.text("titel"), "Remis · Vereinbart")
        v.tippe("zurueck")
        self.assertIsNone(v.suche("start-zu-zweit"))
        v.tippe("start-weiterspielen")
        self.assertEqual(self.zuege(), "e2e4 e7e5 g1f3 b8c6".split())
        self.schliesse()
        self.assertEqual([(p["stufe"], p["grund"]) for p in self.archiv()], [(0, "vereinbart")])

    def test_neue_partie_beendet_nur_die_derselben_art(self):
        v = self.starte()
        self.ziehe_alle("e2e4 e7e5")
        v.tippe("zurueck")
        self.neue_partie(stufe=1, farbe="b")
        self.warte_zuege(1)                     # der Computer spielt Weiß
        self.assertGreater(self.oben("e7"), self.oben("e2"))
        self.ziehe("e7", "e6")
        self.warte_zuege(3)
        v.tippe("zurueck")
        self.assertFalse((self.daten / "partien").exists())
        v.tippe("start-spielen")
        v.tippe("zu-zweit")
        v.tippe("start")
        self.assertEqual(self.zuege(), [])
        nummern = json.loads(v.js("JSON.stringify([zustand.bretter.partie.nr, zustand.bretter.zuzweit.nr])"))
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("start-weiterspielen"))
        self.schliesse()
        p, = self.archiv()
        self.assertEqual((p["stufe"], p["grund"], p["zuege"]), (0, "abgebrochen", ["e2e4", "e7e5"]))
        self.assertEqual(len({p["nr"], *nummern}), 3)       # alle drei womöglich in derselben Sekunde begonnen

    def test_neue_partie_nach_dem_ende_bleibt_bei_der_art(self):
        """Zuletzt begonnen ist die zu zweit, beendet die gegen den Computer: „Start“ lässt die andere offen."""
        self.partie("e2e4 e7e5".split())
        v = self.starte()
        self.ziehe_alle("d2d4 d7d5 c2c4")
        v.tippe("zurueck")
        v.tippe("start-weiterspielen")
        v.tippe("aufgeben")
        v.tippe("aufgeben-ja")
        v.tippe("neue-partie")
        self.assertTrue(v.suche("stufe-6").property("gewaehlt"))
        v.tippe("start")
        v.tippe("zurueck")
        self.assertEqual(v.suche("start-zu-zweit").property("rechts"), "Zu zweit · Zug 2")
        v.tippe("start-zu-zweit")
        v.tippe("aufgeben")
        v.tippe("gibt-auf")
        v.tippe("neue-partie")
        self.assertTrue(v.suche("zu-zweit").property("gewaehlt"))
        self.schliesse()
        self.assertEqual([(p["stufe"], p["grund"]) for p in self.archiv()], [(6, "aufgabe"), (0, "aufgabe")])

    def test_liste_bleibt_nach_dem_neustart_gleich(self):
        self.partie("e2e4 e7e5".split())        # früher begonnen, später beendet
        v = self.starte()
        self.ziehe_alle("d2d4 d7d5")
        v.tippe("zurueck")
        v.tippe("start-partien")                # das Archiv ist geladen
        v.tippe("zurueck")
        for zeile, ende in (("start-zu-zweit", "gibt-auf"), ("start-weiterspielen", "aufgeben-ja")):
            v.tippe(zeile)
            v.tippe("aufgeben")
            v.tippe(ende)
            v.tippe("zurueck")
        liste = "JSON.stringify((zustand.ladePartien(l => stapel.liste = l.map(p => p.stufe)), stapel.liste))"
        self.assertEqual(json.loads(v.js(liste)), [0, 6])
        self.schliesse()
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1000"), was="Archiv")
        self.assertEqual(json.loads(v.js(liste)), [0, 6])

    def test_ohne_schachprogramm(self):
        """Zu zweit braucht es kein Schachprogramm."""
        v = self.starte()
        v.js("zustand.engineAus = true")
        self.ziehe_alle("e2e4 e7e5")
        self.assertEqual(self.zuege(), ["e2e4", "e7e5"])
        v.js("zustand.engineAus = false")
        v.warte(1)
        self.assertEqual(len(self.zuege()), 2)


if __name__ == "__main__":
    unittest.main()
