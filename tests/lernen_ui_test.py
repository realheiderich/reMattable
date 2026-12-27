"""Lektionen und Aufgaben in der Oberfläche: .werkzeuge/venv/bin/python tests/lernen_ui_test.py
Mit BILDER=<ordner> entstehen Bildschirmfotos."""
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oberflaeche_test import WURZEL, Basis  # noqa: E402

BILDER = os.environ.get("BILDER")
VERBORGEN = {"short", "long", "veryLong", "crushing", "advantage", "equality", "master", "masterVsMaster", "superGM", "oneMove"}
GRUNDREIHE = "7k/5ppp/8/8/8/8/5PPP/3RR1K1 b - - 0 1"


def node(skript):
    return json.loads(subprocess.run(["node", "-e", skript], cwd=WURZEL / "tests", check=True, capture_output=True, text=True).stdout)


def lektionen():
    daten = WURZEL / "app/daten"
    if (daten / "lektionen.js").exists():
        return node("console.log(JSON.stringify(require('./lade').ladeDaten('lektionen').LEKTIONEN))")
    alle = []
    for teil in ("1-2", "3-4"):
        if (daten / f"lektionen-{teil}.js").exists():
            name = "LEKTIONEN_" + teil.replace("-", "_")
            alle += node(f"console.log(JSON.stringify(require('./lade').ladeDaten('lektionen-{teil}').{name}))")
    return alle


class LernBasis(Basis):

    def stand(self, **teile):
        s = dict(fassung=1, wahl=dict(stufe=1, farbe="w", ruecknahme=False), wertung=dict(wert=800, zahl=0),
                 karten=[], themen={}, lektionen={}, gesehen=[])
        s.update(teile)
        (self.daten / "stand").write_text(json.dumps(s))

    def setze_lektionen(self, liste):
        self.v.js("zustand.lektionenGeladen = " + json.dumps(liste))

    def lektion(self, *schritte):
        self.oeffne()
        self.setze_lektionen([dict(id="t", stufe=1, titel="Probe", schritte=list(schritte))])
        self.v.js("gehe('SeiteLektion', {id: 't'})")
        self.schnell()

    def brett(self, name):
        wert = self.v.suche("loesen").property(name)
        return wert.toVariant() if hasattr(wert, "toVariant") else wert

    def schnell(self):
        self.v.suche("loesen").setProperty("pause", 10)

    def warte_status(self, *status):
        self.v.warte_bis(lambda: self.v.suche("loesen") and self.brett("status") in status, was=f"Status {status}")

    def spiele(self, uci):
        self.v.tippe("feld-" + uci[:2])
        self.v.tippe("feld-" + uci[2:4])
        if len(uci) == 5:
            self.v.warte(0.3)
            self.v.tippe("umwandlung-" + uci[4])

    def loese(self):
        """Spielt die Lösungszüge der gestellten Aufgabe."""
        self.warte_status("dran")
        linie = self.brett("linie")
        for i in range(0, len(linie), 2):
            self.warte_status("dran")
            self.spiele(linie[i][0])
            self.assertFalse(self.brett("falsch"), linie[i][0])
            if self.brett("status") == "geloest":
                break
        self.warte_status("geloest")

    def waehle_falsch(self, erlaubt):
        fen = self.fen()
        zuege = node("const R = require('./lade').lade('regeln'); const s = R.ausFen(%s);"
                     "console.log(JSON.stringify(R.legaleZuege(s).filter(z => !z.umw && R.lage([R.ziehe(s, z)]).ende !== 'matt').map(z => R.uci(z))))"
                     % json.dumps(fen))
        return [z for z in zuege if z not in erlaubt][0]

    def fen(self):
        figuren = [self.figur(f"{l}{r}") for r in range(8, 0, -1) for l in "abcdefgh"]
        reihen = []
        for r in range(8):
            text = "".join(f or "1" for f in figuren[r * 8:r * 8 + 8])
            for n in range(8, 1, -1):
                text = text.replace("1" * n, str(n))
            reihen.append(text)
        return "/".join(reihen) + f" {self.brett('stellung')['amZug']} - - 0 1"

    def foto(self, name):
        if BILDER:
            self.v.foto(Path(BILDER) / f"{name}.png")

    def status(self):
        return self.v.text("status")


class Lernen(LernBasis):
    # ----- Lektionen -----

    def test_liste(self):
        alle = [dict(id=f"l{i}", stufe=1, titel=f"Lektion {i}", schritte=[]) for i in range(11)]
        alle.append(dict(id="z", stufe=2, titel="Zwei", schritte=[dict(art="zeigen", text="", fen="4k3/8/8/8/8/8/8/4K3 w - - 0 1")]))
        self.stand(lektionen={"l0": {"schritt": 0, "fertig": True}})
        self.oeffne()
        self.setze_lektionen(alle)
        self.v.tippe("start-lernen")
        self.assertIsNotNone(self.v.suche("lektion-l0"))
        self.assertIsNone(self.v.suche("lektion-l8"))
        self.foto("lektionen")
        self.v.tippe("blatt-vor")
        self.assertIsNotNone(self.v.suche("lektion-l8"))
        self.v.tippe("stufe-2")
        self.v.tippe("lektion-z")
        self.v.tippe("zurueck")
        self.assertIsNotNone(self.v.suche("lektion-z"))   # Reiter gemerkt

    def test_zeigen(self):
        self.lektion(dict(art="zeigen", text="Zwei Züge.", fen="4k3/3p4/8/4P3/8/8/8/4K3 b - - 0 1", zuege=["d7d5", "e5d6"],
                          pfeile=["d7d5"], felder=["d6"]),
                     dict(art="zeigen", text="Ende.", fen="4k3/8/8/8/8/8/8/4K3 w - - 0 1"))
        self.foto("lektion-zeigen")
        self.v.tippe("feld-e5")
        self.v.tippe("weiter")
        self.assertEqual(self.figur("d5"), "p")
        self.v.tippe("weiter")
        self.assertEqual((self.figur("d6"), self.figur("d5")), ("P", ""))
        self.v.tippe("weiter")
        self.assertEqual(self.v.text("angabe"), "2/2")
        self.v.tippe("weiter")
        self.assertIsNotNone(self.v.suche("start-spielen"))
        self.assertTrue(self.v.js("zustand.lektion('t').fertig"))

    def test_zug_falsch_hinweis_loesung(self):
        self.lektion(dict(art="zug", text="Schlage beide Bauern.", fen="7k/8/8/3p3p/8/8/8/3R2K1 w - - 0 1",
                          linie=[["d1d5"], "h8g7", ["d5h5"]], hinweis="Schau die Linie."))
        self.spiele("d1a1")
        self.assertEqual((self.figur("d1"), self.figur("a1"), self.status()), ("R", "", "Falsch"))
        self.assertEqual(self.v.text("text"), "Schau die Linie.")
        self.assertIsNone(self.v.suche("loesung"))
        self.spiele("d1b1")
        self.foto("lektion-falsch")
        self.v.tippe("loesung")
        self.assertEqual(self.figur("d5"), "R")
        self.v.tippe("weiter")
        self.v.tippe("weiter")
        self.assertEqual(self.figur("h5"), "R")
        self.foto("lektion-loesung")
        self.v.tippe("nochmal")
        self.assertEqual((self.figur("d1"), self.status()), ("R", "Weiß am Zug"))
        self.spiele("d1d5")
        self.warte_status("dran")
        self.assertEqual((self.figur("g7"), self.status()), ("k", "Richtig"))
        self.spiele("d5h5")
        self.assertEqual((self.brett("status"), self.status()), ("geloest", "Richtig"))
        self.v.tippe("weiter")

    def test_zug_alternativen_und_matt(self):
        schritt = dict(art="zug", text="Matt.", fen="6k1/5ppp/8/8/8/8/5PPP/3RR1K1 w - - 0 1", linie=[["e1e8"]], matt=True, hinweis="h")
        zweite = dict(art="zug", text="Entwickle.", fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                      linie=[["g1f3", "b1c3"]], hinweis="h")
        self.lektion(schritt, zweite)
        self.spiele("d1d8")     # anderes Matt
        self.assertEqual(self.brett("status"), "geloest")
        self.v.tippe("weiter")
        self.spiele("b1c3")
        self.assertEqual(self.brett("status"), "geloest")

    def test_aufgaben_in_lektion(self):
        self.stand()
        self.lektion(dict(art="aufgaben", text="Gabeln.", thema="fork", von=700, bis=1200, anzahl=3),
                     dict(art="zeigen", text="Ende.", fen="4k3/8/8/8/8/8/8/4K3 w - - 0 1"))
        for i in range(3):
            self.warte_status("dran")
            self.assertTrue(self.status().startswith(f"Aufgabe {i + 1}/3"), self.status())
            if i == 0:
                self.foto("lektion-aufgabe")
            self.loese()
            self.v.tippe("weiter")
        self.assertEqual(self.v.text("angabe"), "2/2")
        self.assertEqual(self.v.js("zustand.stand.wertung.zahl"), 0)

    def ausspielen(self, fen, ziel, zuege, zug=None, seite="w"):
        self.lektion(dict(art="ausspielen", text="Los.", fen=fen, seite=seite, ziel=ziel, zuege=zuege))
        if zug:
            self.spiele(zug)
        self.v.warte_bis(lambda: "eschafft" in self.status(), was="Ausgang")
        return self.status()

    def test_ausspielen_matt_und_neustart(self):
        self.assertEqual(self.ausspielen("6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "matt", 2, "d1d8"), "Geschafft · Matt")
        self.foto("ausspielen-geschafft")
        self.v.tippe("nochmal")
        self.assertEqual((self.status(), self.figur("d1")), ("Zug 1 von 2", "R"))
        self.spiele("g1f1")
        self.assertIsNotNone(self.v.suche("wartet"))
        self.v.warte_bis(lambda: self.brett("status") == "frei", was="Antwort")
        self.foto("ausspielen-lauf")
        self.spiele("f1g1")
        self.assertEqual(self.status(), "Nicht geschafft · Zu viele Züge")

    def test_ausspielen_patt(self):
        self.assertEqual(self.ausspielen("7k/8/8/6Q1/8/8/8/6K1 w - - 0 1", "matt", 9, "g5g6"), "Nicht geschafft · Patt")
        self.foto("ausspielen-patt")

    def test_ausspielen_umwandlung(self):
        self.assertEqual(self.ausspielen("8/4P3/8/8/8/7k/8/6K1 w - - 0 1", "umwandlung", 3, "e7e8q"), "Geschafft")

    def test_ausspielen_umwandlung_geschlagen(self):
        self.assertIn("Nicht geschafft", self.ausspielen("8/3kP3/8/8/8/8/8/6K1 w - - 0 1", "umwandlung", 3, "e7e8q"))

    def test_ausspielen_remis(self):
        self.assertEqual(self.ausspielen("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1", "remis", 5, "e1e2"), "Geschafft · Kein Matt möglich")

    def test_ausspielen_remis_gehalten(self):
        self.assertEqual(self.ausspielen("4k3/8/8/8/8/8/r7/4K2R w - - 0 1", "remis", 1, "e1f1"), "Geschafft")

    def test_ausspielen_remis_verloren(self):
        self.assertEqual(self.ausspielen("8/8/8/4k3/8/4K3/8/7r w - - 0 1", "remis", 1, "e3d3"),
                         "Nicht geschafft · Stellung verloren")

    def test_ausspielen_computer_beginnt(self):
        self.lektion(dict(art="ausspielen", text="Los.", fen="4k3/8/8/8/8/8/P7/4K3 b - - 0 1", seite="w", ziel="umwandlung", zuege=20))
        self.v.warte_bis(lambda: self.brett("status") == "frei", was="Zug des Computers")
        self.assertNotEqual(self.figur("e8"), "k")

    # ----- Aufgaben -----

    def test_wertung_und_karte(self):
        self.oeffne()
        self.v.tippe("start-aufgaben")
        self.foto("aufgaben-anfang")
        self.v.tippe("anfang-800")
        self.assertEqual(self.v.text("wertung"), "800")
        self.foto("aufgaben-wertung")
        self.v.tippe("ueben")
        self.warte_status("dran")
        self.schnell()
        self.foto("aufgabe")
        self.assertIsNone(self.v.suche("loesung"))
        self.spiele(self.waehle_falsch(self.brett("linie")[0]))
        self.assertEqual(self.status(), "Falsch")
        nach = self.v.js("zustand.stand.wertung.wert")
        self.assertLess(nach, 800)
        self.assertEqual(self.v.js("zustand.stand.karten.length"), 1)
        self.foto("aufgabe-falsch")
        self.loese()
        self.assertEqual(self.v.js("zustand.stand.wertung.wert"), nach)    # nur der erste Versuch
        self.assertEqual(self.v.text("aenderung"), f"−{int(800 - nach)}")
        self.foto("aufgabe-geloest")
        self.v.tippe("weiter")
        self.loese()
        self.assertGreater(self.v.js("zustand.stand.wertung.wert"), nach)
        self.assertEqual(self.v.js("zustand.stand.wertung.zahl"), 2)
        self.assertEqual(self.v.js("zustand.stand.karten.length"), 1)

    def test_loesung_zaehlt_als_falsch(self):
        self.stand()
        self.oeffne()
        self.v.js("gehe('SeiteAufgabe', {modus: 'ueben'})")
        self.warte_status("dran")
        self.spiele(self.waehle_falsch(self.brett("linie")[0]))
        self.v.tippe("loesung")
        while self.brett("folge"):
            self.v.tippe("weiter")
        self.foto("aufgabe-loesung")
        self.assertEqual(self.v.js("zustand.stand.wertung.zahl"), 1)
        alt = self.fen()
        self.v.tippe("weiter")
        self.warte_status("dran")
        self.assertNotEqual(self.fen(), alt)

    def test_karte_wird_faellig_matt_und_umwandlung(self):
        morgen = int((time.time() + 86400) * 1000)
        karten = [
            dict(id="spaeter", stufe=0, faellig=morgen, fen=GRUNDREIHE, zuege=["h8g8", "e1e8"], wertung=800, themen=["mate"]),
            dict(id="matt", stufe=0, faellig=1, fen=GRUNDREIHE, zuege=["h8g8", "e1e8"], wertung=800, themen=["mateIn1", "short"]),
            dict(id="umw", stufe=2, faellig=2, fen="8/4P3/7k/8/8/8/8/6K1 b - - 0 1", zuege=["h6g7", "e7e8q"], wertung=800, themen=["promotion"]),
            dict(id="p5-12", stufe=0, faellig=3, fen="7k/8/8/3p4/8/8/8/3R2K1 w - - 0 1", gut=["d1d5"]),
        ]
        self.stand(karten=karten)
        self.oeffne()
        self.assertEqual(self.v.js("zustand.faelligeKarten().length"), 3)
        self.v.tippe("start-aufgaben")
        self.foto("aufgaben")
        self.v.tippe("wiederholen")
        self.warte_status("dran")
        self.assertEqual(self.v.text("angabe"), "Noch 3")
        self.spiele("d1d8")     # anderes Matt als die Lösung
        self.assertEqual(self.status(), "Gelöst")
        self.assertEqual(self.v.text("themen-der-aufgabe"), "Matt in 1")
        self.v.tippe("weiter")
        self.warte_status("dran")
        self.spiele("e7e8r")
        self.assertEqual(self.status(), "Falsch")
        self.spiele("e7e8q")
        self.assertEqual(self.status(), "Gelöst")
        self.v.tippe("weiter")
        self.warte_status("dran")
        self.assertEqual(self.status(), "Weiß am Zug")
        self.spiele("d1d5")
        self.v.tippe("weiter")
        self.assertIsNotNone(self.v.suche("wiederholen"))
        stufen = self.v.js("zustand.stand.karten.map(k => k.id + ':' + k.stufe).join(' ')")
        self.assertEqual(stufen, "spaeter:0 matt:1 umw:0 p5-12:1")
        self.assertEqual(self.v.js("zustand.stand.wertung.zahl"), 0)

    def test_themen_und_schwaechen(self):
        self.stand(themen={"fork": {"richtig": 2, "falsch": 8, "letzte": "0000000011"},
                           "short": {"richtig": 0, "falsch": 9, "letzte": "000000000"}})
        self.oeffne()
        self.v.tippe("start-aufgaben")
        self.assertIsNotNone(self.v.suche("schwaechen"))
        self.v.tippe("schwaechen")
        self.warte_status("dran")
        self.assertEqual(self.v.text("titel"), "Gabel")
        self.v.tippe("zurueck")
        self.v.tippe("themen")
        for i, name in enumerate(("taktik", "matt", "phasen")):
            self.v.tippe(f"gruppe-{i}")
            self.foto("themen-" + name)
        self.v.tippe("gruppe-1")
        self.v.tippe("thema-balestraMate")     # sehr selten: sucht in vielen Bändern
        self.warte_status("dran")
        self.assertIn("balestraMate", self.v.js("zustand.aufgabenGeladen.liste.map(a => a.themen.join(' ')).join(' ')"))
        self.loese()
        self.assertIn("Balestra-Matt", self.v.text("themen-der-aufgabe"))

    def test_alle_themen_benannt(self):
        da = set()
        for datei in (WURZEL / "app/daten/aufgaben").glob("*.txt"):
            for zeile in datei.read_text().splitlines():
                da.update(zeile.split(";")[4].split())
        namen = set(node("console.log(JSON.stringify(Object.keys(require('./lade').ladeDaten('themen').THEMEN)))"))
        self.assertEqual(da - namen - VERBORGEN, set())
        self.assertEqual(namen & VERBORGEN, set())

    # ----- Alle Lektionen -----

    def test_lektionskennungen_eindeutig(self):
        """Gleiche id: es öffnet sich immer die erste, und der Fortschritt wird geteilt."""
        ids = [l["id"] for l in lektionen()]
        self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [])

    # In vier Teilen, damit sie gleichzeitig laufen können
    def test_alle_lektionen_1(self):
        self.spiele_lektionen(0)

    def test_alle_lektionen_2(self):
        self.spiele_lektionen(1)

    def test_alle_lektionen_3(self):
        self.spiele_lektionen(2)

    def test_alle_lektionen_4(self):
        self.spiele_lektionen(3)

    def spiele_lektionen(self, teil):
        self.stand()
        alle = lektionen()
        for nr, l in enumerate(alle):    # doppelte Kennungen meldet der Test oben; hier trotzdem alle spielen
            if l["id"] in [a["id"] for a in alle[:nr]]:
                l["id"] += f"-{nr}"
        self.oeffne()
        self.setze_lektionen(alle)
        alle = alle[teil::4]
        for lektion in alle:
            self.v.js(f"gehe('SeiteLektion', {{id: {json.dumps(lektion['id'])}}})")
            self.schnell()
            zahl = len(lektion["schritte"])
            for nr, s in enumerate(lektion["schritte"]):
                with self.subTest(lektion=lektion["id"], schritt=nr + 1):
                    self.assertEqual(self.v.text("angabe") or f"{nr + 1}/{zahl}", f"{nr + 1}/{zahl}")
                    if nr == 0:
                        self.foto("alle-" + lektion["id"])
                    getattr(self, "durch_" + s["art"])(s)
            self.v.warte_bis(lambda: self.v.suche("loesen") is None, was="Ende der Lektion")
            self.assertTrue(self.v.js(f"zustand.lektion({json.dumps(lektion['id'])}).fertig"), lektion["id"])
        print(f"{len(alle)} Lektionen, {sum(len(l['schritte']) for l in alle)} Schritte durchgespielt", file=sys.stderr)

    def durch_zeigen(self, s):
        for zug in s.get("zuege", []):
            self.v.tippe("weiter")
            self.assertEqual(self.brett("letzter"), zug)
        self.v.tippe("weiter")

    def durch_zug(self, s):
        self.loese()
        self.v.tippe("weiter")

    def durch_aufgaben(self, s):
        self.v.warte_bis(lambda: self.brett("status") != "", was="Aufgaben")
        for i in range(s["anzahl"]):
            self.assertTrue(self.status().startswith(f"Aufgabe {i + 1}/{s['anzahl']}"), self.status())
            self.loese()
            self.v.tippe("weiter")

    def durch_ausspielen(self, s):
        # Nicht ausgespielt: nur Start prüfen und als beendet setzen.
        self.assertIsNotNone(self.v.suche("nochmal"))
        self.v.suche("loesen").parentItem().setProperty("ausgang", "ja")
        self.v.warte(0.1)    # die Knopfreihe ordnet sich erst neu
        self.v.tippe("weiter")


if __name__ == "__main__":
    unittest.main()
