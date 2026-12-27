"""Schachuhr: .werkzeuge/venv/bin/python tests/uhr_ui_test.py
Mit BILDER=ordner entstehen Bildschirmfotos."""
import json
import os
import unittest
from pathlib import Path

from oberflaeche_test import START, Basis

MIN = 60000


class Uhr(Basis):
    erlaubt = ("No such file", "/gibt/es/nicht")

    def foto(self, name):
        if os.environ.get("BILDER"):
            self.v.foto(Path(os.environ["BILDER"]) / (name + ".png"))

    def lege(self, w=10 * MIN, b=10 * MIN, bonus=0, zuege="e2e4 e7e5", fen=START, stufe=0, farbe="w"):
        p = dict(fassung=1, nr=1000, stufe=stufe, farbe=farbe, ruecknahme=False, drehen=False, startFen=fen,
                 zuege=zuege.split(), ergebnis="", grund="", uhr=dict(w=w, b=b, bonus=bonus))
        (self.daten / ("partie" if stufe else "zuzweit")).write_text(json.dumps(p))

    def auf(self, **mehr):
        v = self.oeffne(**mehr)
        v.tippe("start-weiterspielen" if (self.daten / "partie").exists() else "start-zu-zweit")
        return v

    def uhr(self):
        return json.loads(self.v.js("JSON.stringify(zustand.partie.uhr)"))

    def test_waehlen_und_spielen(self):
        v = self.oeffne()
        v.tippe("start-spielen")
        v.tippe("zu-zweit")
        self.assertIsNone(v.suche("bonus-0"))
        v.tippe("ruecknahme-an")
        v.tippe("minuten-10")
        self.assertIsNone(v.suche("ruecknahme-an"))
        v.tippe("bonus-5")
        self.foto("uhr-wahl")
        v.tippe("start")
        self.assertEqual((v.text("uhr-w"), v.text("uhr-b")), ("10:00", "10:00"))
        for von, nach in (("e2", "e4"), ("e7", "e5")):      # der erste Zug beider Seiten ist frei
            v.warte(0.3)
            self.ziehe(von, nach)
            self.assertEqual(self.uhr(), dict(w=10 * MIN, b=10 * MIN, bonus=5000))
        self.assertIsNone(v.suche("zuruecknehmen"))
        v.warte(1.2)
        self.foto("uhr-partie")
        self.ziehe("g1", "f3")
        u = self.uhr()
        self.assertEqual(u["b"], 10 * MIN)
        self.assertTrue(10 * MIN + 5000 - 4000 < u["w"] <= 10 * MIN + 5000 - 1200, u)
        self.assertEqual(v.text("uhr-w"), "10:04")
        v.tippe("zurueck")
        v.tippe("start-spielen")                            # die Wahl ist vorbelegt
        self.assertTrue(v.suche("minuten-10").property("gewaehlt") and v.suche("bonus-5").property("gewaehlt"))
        v.tippe("minuten-0")
        self.assertTrue(v.suche("ruecknahme-an").property("gewaehlt"))
        v.tippe("start")
        self.assertIsNone(v.suche("uhr-w"))
        self.assertIsNone(v.js("zustand.partie.uhr"))

    def test_zeit_laeuft_ab(self):
        self.lege(w=1500)
        v = self.auf()
        self.assertEqual(v.text("uhr-w"), "0:02")
        v.tippe("feld-g1")
        v.warte_bis(lambda: v.js("zustand.partie.ergebnis"), 4, "Ende")
        self.assertEqual(v.text("titel"), "Schwarz gewinnt · Zeit")
        self.assertEqual(v.text("uhr-w"), "0:00")
        self.foto("uhr-ende")
        self.ziehe("g1", "f3")
        self.assertEqual(len(self.zuege()), 2)
        v.tippe("auswerten")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung")
        self.schliesse()
        p = json.loads((self.daten / "partien").read_text())
        self.assertEqual((p["ergebnis"], p["grund"], p["uhr"]["w"], p["uhr"]["b"]), ("0-1", "zeit", 0, 10 * MIN))

    def test_remis_wenn_der_andere_nicht_mattsetzen_kann(self):
        """Weiß hat nur noch den König: läuft die Zeit von Schwarz ab, ist es remis."""
        self.lege(b=800, fen="4k3/4p3/8/8/8/8/8/4K3 b - - 0 1", zuege="e8d8 e1d1")
        v = self.auf()
        v.warte_bis(lambda: v.js("zustand.partie.ergebnis"), 4, "Ende")
        self.assertEqual(v.text("titel"), "Remis · Zeit")

    def test_verlassen_haelt_die_uhr_an(self):
        self.lege(w=30000)
        v = self.auf()
        v.warte(1.3)
        v.tippe("zurueck")
        rest = self.uhr()["w"]
        self.assertTrue(26000 < rest <= 28700, rest)
        v.warte(1.5)
        self.assertEqual(self.uhr()["w"], rest)
        self.schliesse()
        self.assertEqual(self.lies("zuzweit")["uhr"]["w"], rest)
        v = self.auf()
        v.warte(0.5)
        self.ziehe("g1", "f3")
        self.assertTrue(rest - 3000 < self.uhr()["w"] <= rest - 500)

    def test_schlaf_zaehlt_nicht(self):
        self.lege(w=30000)
        v = self.auf()
        v.js("""{ const suche = t => t.verbraucht !== undefined ? t : Array.from(t.children).map(suche).find(x => x);
                  const u = suche(this); u.seit = u.seit - 3600000; u.zaehle(); }""")
        self.assertEqual(v.js("zustand.partie.ergebnis"), "")
        self.ziehe("g1", "f3")
        self.assertGreater(self.uhr()["w"], 26000)

    def test_gegen_den_computer(self):
        for farbe in "wb":
            with self.subTest(farbe=farbe):
                self.lege(stufe=6, farbe=farbe, bonus=10000, zuege="e2e4 e7e5" if farbe == "w" else "e2e4 e7e5 g1f3")
                v = self.auf()
                v.warte(0.3)
                self.ziehe(*(("g1", "f3") if farbe == "w" else ("b8", "c6")))
                self.warte_zuege(4 if farbe == "w" else 5)
                u = self.uhr()
                for f in "wb":          # beide haben ihren Zug bezahlt und den Bonus bekommen
                    self.assertTrue(10 * MIN + 10000 - 6000 < u[f] < 10 * MIN + 10000, u)
                if farbe == "w":
                    self.foto("uhr-computer")
                self.schliesse()

    def test_die_zeit_des_computers_laeuft_ab(self):
        self.lege(b=300, stufe=12)
        v = self.auf()
        self.ziehe("g1", "f3")
        v.warte_bis(lambda: v.js("zustand.partie.ergebnis"), 5, "Ende")
        self.assertEqual(v.text("titel"), "Gewonnen · Zeit")
        v.warte(1.5)                    # sein verspäteter Zug kommt nicht mehr an
        self.assertEqual(len(self.zuege()), 3)

    def test_ausfall_des_schachprogramms_gewinnt_keine_partie(self):
        self.lege(b=1500, stufe=6)
        v = self.auf()
        v.js("zustand.engineAus = true")
        v.js("zustand.maschine.abbrechen()")
        v.js("zustand.maschine = { spiele: () => {}, abbrechen: () => {}, empfange: () => {}, neuGestartet: () => {} }")
        self.ziehe("g1", "f3")
        v.js("zustand.engineAus = true")
        v.warte(2.5)
        self.assertEqual(v.js("zustand.partie.ergebnis"), "")

    def test_aufgeben_und_remis_halten_die_zeit_fest(self):
        self.lege(w=30000)
        v = self.auf()
        v.warte(1.2)
        v.tippe("aufgeben")
        v.tippe("gibt-auf")
        self.assertEqual(v.text("titel"), "Schwarz gewinnt · Aufgabe")
        self.assertLessEqual(self.uhr()["w"], 28800)

    def test_viele_zuege_unter_den_uhren(self):
        hin = "g1f3 g8f6 b1c3 b8c6 f3g1 f6g8 e2e3 e7e6 g1f3 g8f6 a2a3 a7a6 b2b3 b7b6 h2h3 h7h6 g2g3 g7g6 d2d3 d7d6 c1b2 c8b7 f1g2 f8g7"
        self.lege(zuege=hin)
        v = self.auf()
        self.assertEqual((v.text("zug-24"), v.text("zug-11"), v.text("zug-10")), ("Lg7", "a3", None))   # zwei Spalten zu fünf
        letzte = v.suche("zug-24")
        self.assertLessEqual(letzte.mapToItem(v.wurzel, 0, letzte.height()).y(), 1560)
        self.foto("uhr-viele")

    def test_kaputte_uhr(self):
        self.lege()
        p = self.lies("zuzweit")
        for uhr in ({}, "x", dict(w="1", b=1, bonus=0)):
            with self.subTest(uhr=uhr):
                (self.daten / "zuzweit").write_text(json.dumps(p | dict(uhr=uhr)))
                v = self.oeffne()
                self.assertIsNone(v.suche("start-zu-zweit"))
                self.schliesse()


if __name__ == "__main__":
    unittest.main()
