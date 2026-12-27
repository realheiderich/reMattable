"""Tests der Oberfläche mit echtem Hintergrundprogramm und Stockfish: .werkzeuge/venv/bin/python tests/oberflaeche_test.py"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "werkzeuge"))
from vorschau import STOCKFISH, Vorschau  # noqa: E402

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def baue_rcc(ziel):
    """resources.rcc aus application.qrc; Seiten, die es noch nicht gibt, bleiben draußen."""
    app = WURZEL / "app"
    baum = ET.parse(app / "application.qrc")
    gruppe = baum.getroot().find("qresource")
    for eintrag in list(gruppe):
        name = eintrag.text
        if not (app / name).exists():
            gruppe.remove(eintrag)
            continue
        eintrag.set("alias", name)
        eintrag.text = str(app / name)
    qrc = ziel.with_suffix(".qrc")
    baum.write(qrc)
    subprocess.run([str(WURZEL / ".werkzeuge/venv/bin/pyside6-rcc"), "--binary", "--no-compress", "-o", str(ziel), str(qrc)], check=True)
    return ziel


class Basis(unittest.TestCase):
    erlaubt = ()    # Meldungen, die dieser Test erwartet

    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp(prefix="oberflaeche-"))
        self.daten = self.ordner / "daten"
        self.daten.mkdir()
        self.v = None
        self.addCleanup(shutil.rmtree, self.ordner)

    def tearDown(self):
        if self.v:
            self.schliesse()

    def oeffne(self, **mehr):
        self.v = Vorschau(daten=self.daten, **mehr)
        self.v.warte_bis(lambda: self.v.suche("start-spielen"), was="Startseite")
        return self.v

    def schliesse(self):
        v, self.v = self.v, None
        v.schliesse()
        fremd = [m for m in v.meldungen if "font family" not in m and not any(e in m for e in self.erlaubt)]
        self.assertEqual(fremd, [])

    # ----- Hilfen -----

    def partie(self, zuege=(), fen=START, farbe="w", stufe=6, ruecknahme=False):
        """Legt eine laufende Partie in den Speicher."""
        p = dict(fassung=1, nr=1000, stufe=stufe, farbe=farbe, ruecknahme=ruecknahme, startFen=fen,
                 zuege=list(zuege), ergebnis="", grund="")
        (self.daten / "partie").write_text(json.dumps(p))

    def weiter(self):
        self.oeffne().tippe("start-weiterspielen")
        return self.v

    def lies(self, name):
        return json.loads((self.daten / name).read_text())

    def zuege(self):
        return self.v.js("zustand.partie.zuege.join(' ')").split()

    def warte_zuege(self, zahl):
        self.v.warte_bis(lambda: len(self.zuege()) == zahl, was=f"{zahl} Züge")

    def ziehe(self, von, nach):
        self.v.tippe("feld-" + von)
        self.v.tippe("feld-" + nach)

    def figur(self, feld):
        return self.v.suche("feld-" + feld).property("figur")

    def neue_partie(self, stufe=6, farbe="w", ruecknahme=False):
        self.v.tippe("start-spielen")
        self.v.tippe(f"stufe-{stufe}")
        self.v.tippe("farbe-" + farbe)
        self.v.tippe("ruecknahme-" + ("an" if ruecknahme else "aus"))
        self.v.tippe("start")


class Navigation(Basis):
    erlaubt = ("No such file",)

    def test_start(self):
        v = self.oeffne()
        for name in ("lernen", "aufgaben", "spielen", "partien"):
            self.assertIsNotNone(v.suche("start-" + name))
        self.assertEqual(v.text("titel"), "reMattable")
        self.assertIsNone(v.suche("start-weiterspielen"))
        self.assertIsNone(v.suche("meldung"))

    def test_fehlende_seite_stuerzt_nicht_ab(self):
        v = self.oeffne()
        v.js("gehe('SeiteGibtEsNicht')")
        self.assertEqual(v.text("titel"), "Seite fehlt")
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("start-spielen"))

    def test_pfeil_der_startseite_schliesst(self):
        v = self.oeffne()
        self.neue_partie()
        self.ziehe("e2", "e4")
        self.warte_zuege(2)
        zuege = self.zuege()
        v.tippe("zurueck")
        while v.text("titel") != "reMattable":
            v.tippe("zurueck")
        v.tippe("zurueck")      # zu schnell hinterher
        v.warte(0.3)
        self.assertFalse(v.geschlossen)
        v.warte(1)
        v.tippe("zurueck")
        v.warte_bis(lambda: v.geschlossen, was="Schließen")
        v.warte(0.5)            # nichts läuft nach
        self.schliesse()
        self.assertEqual(self.lies("partie")["zuege"], zuege)
        self.oeffne().tippe("start-weiterspielen")
        self.assertEqual(self.zuege(), zuege)

    def test_seitenstapel(self):
        v = self.oeffne()
        v.js("gehe('SeiteNeuePartie')")
        v.js("merke('gemerkt')")
        v.js("gehe('SeiteStart', 1)")
        v.js("ersetze('SeiteStart', 2)")    # dieselbe Seite noch einmal
        self.assertEqual(v.js("stapel.map(s => s.name + ':' + s.daten).join(' ')"),
                         "SeiteStart:undefined SeiteNeuePartie:gemerkt SeiteStart:2")
        v.js("zurueck()")
        self.assertIsNotNone(v.suche("stufe-1"))
        v.js("zurueck()")
        v.js("zurueck()")
        self.assertIsNotNone(v.suche("start-spielen"))


class Spielen(Basis):
    def test_neue_partie_zug_und_antwort(self):
        v = self.oeffne()
        self.neue_partie(stufe=6)
        self.assertEqual(v.text("titel"), "Stufe 6")
        v.tippe("feld-g1")
        self.assertEqual(v.js("zustand.stand.wahl.stufe"), 6)
        v.tippe("feld-f3")
        self.assertEqual(self.zuege()[0], "g1f3")
        self.assertEqual(v.text("zug-1"), "Sf3")
        self.assertIsNotNone(v.suche("wartet"))
        self.warte_zuege(2)
        self.assertIsNone(v.suche("wartet"))
        self.assertTrue(v.text("zug-2"))
        v.warte(0.2)
        self.assertEqual(self.lies("partie")["zuege"], self.zuege())
        self.assertEqual(self.lies("stand")["wahl"], {"stufe": 6, "farbe": "w", "ruecknahme": False, "drehen": False, "minuten": 0, "bonus": 0})

    def test_anfaengerstufe_antwortet(self):
        self.oeffne()
        self.neue_partie(stufe=1)
        self.ziehe("e2", "e4")
        self.warte_zuege(2)

    def test_schwarz(self):
        v = self.oeffne()
        self.neue_partie(farbe="b")
        self.warte_zuege(1)
        a1, h8 = v.suche("feld-a1"), v.suche("feld-h8")
        self.assertEqual((a1.x(), a1.y()), (833, 0))
        self.assertEqual((h8.x(), h8.y()), (0, 833))
        self.ziehe("e7", "e5")
        self.assertEqual(self.zuege()[1], "e7e5")
        self.warte_zuege(3)

    def test_illegaler_zug(self):
        v = self.oeffne()
        self.neue_partie()
        self.ziehe("e2", "e5")
        self.ziehe("e7", "e5")      # fremde Figur
        self.ziehe("a1", "a3")
        self.ziehe("d4", "d5")      # leeres Feld
        self.assertEqual(self.zuege(), [])
        v.tippe("feld-e2")
        v.tippe("feld-d2")          # andere eigene Figur: Auswahl wechselt
        v.tippe("feld-d4")
        self.assertEqual(self.zuege(), ["d2d4"])
        self.ziehe("e2", "e4")      # der Computer ist am Zug
        self.assertEqual(self.zuege(), ["d2d4"])

    def test_umwandlung_in_springer(self):
        self.partie(fen="8/4P2k/8/8/8/8/8/K7 w - - 0 1")
        v = self.weiter()
        self.ziehe("e7", "e8")
        self.assertIsNotNone(v.suche("umwandlung-q"))
        v.tippe("feld-c3")          # daneben: bricht ab
        self.assertIsNone(v.suche("umwandlung-q"))
        self.assertEqual(self.zuege(), [])
        self.ziehe("e7", "e8")
        v.warte(0.3)
        v.tippe("umwandlung-n")
        self.assertEqual(self.zuege()[0], "e7e8n")
        self.assertEqual(self.figur("e8"), "N")
        self.assertEqual(v.text("zug-1"), "e8=S")

    def test_ruecknahme(self):
        v = self.oeffne()
        self.neue_partie(ruecknahme=True)
        self.assertIsNone(v.suche("zuruecknehmen"))
        self.ziehe("e2", "e4")
        v.tippe("zuruecknehmen")    # mitten im Zug des Computers
        self.assertEqual(self.zuege(), [])
        v.warte(1.5)
        self.assertEqual(self.zuege(), [])
        self.ziehe("d2", "d4")
        self.warte_zuege(2)
        self.ziehe("c2", "c4")
        self.warte_zuege(4)
        v.tippe("zuruecknehmen")
        self.assertEqual(len(self.zuege()), 2)
        self.assertIsNone(v.suche("zug-3"))

    def test_ohne_ruecknahme_kein_knopf(self):
        v = self.oeffne()
        self.neue_partie()
        self.ziehe("e2", "e4")
        self.assertIsNone(v.suche("zuruecknehmen"))


class Ende(Basis):
    def pruefe_archiv(self, ergebnis, grund):
        self.v.warte(0.2)
        zeilen = (self.daten / "partien").read_text().splitlines()
        self.assertEqual(len(zeilen), 1)
        p = json.loads(zeilen[0])
        self.assertEqual((p["ergebnis"], p["grund"]), (ergebnis, grund))
        self.assertIn(f'[Result "{ergebnis}"]', (self.daten / "pgn").read_text())
        self.v.tippe("zurueck")
        self.assertIsNone(self.v.suche("start-weiterspielen"))

    def test_matt(self):
        self.partie(["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6"])
        v = self.weiter()
        self.ziehe("h5", "f7")
        self.assertEqual(v.text("titel"), "Gewonnen · Matt")
        self.assertEqual(v.text("zug-7"), "Dxf7#")
        self.assertIsNotNone(v.suche("auswerten"))
        self.assertIsNone(v.suche("aufgeben"))
        v.tippe("feld-c4")
        v.tippe("feld-b3")
        self.assertEqual(len(self.zuege()), 7)
        self.pruefe_archiv("1-0", "matt")

    def test_matt_des_computers(self):
        self.partie(["f2f3", "e7e5", "g2g4"], stufe=12)
        v = self.weiter()
        v.warte_bis(lambda: v.text("titel") == "Verloren · Matt", was="Matt")
        self.pruefe_archiv("0-1", "matt")

    def test_patt(self):
        self.partie(fen="7k/8/8/6Q1/8/8/8/K7 w - - 0 1")
        v = self.weiter()
        self.ziehe("g5", "g6")
        self.assertEqual(v.text("titel"), "Remis · Patt")

    def test_remis_nur_bei_dreifacher_wiederholung(self):
        runde = ["g1f3", "g8f6", "f3g1", "f6g8"]
        self.partie(runde)
        v = self.weiter()
        self.assertIsNone(v.suche("remis"))
        self.schliesse()
        self.partie(runde * 2)
        v = self.weiter()
        v.tippe("remis")
        self.assertEqual(v.text("titel"), "Remis · Dreifache Wiederholung")
        self.pruefe_archiv("1/2-1/2", "dreifach")

    def test_aufgeben_mit_rueckfrage(self):
        self.partie(["e2e4", "e7e5"])
        v = self.weiter()
        v.tippe("aufgeben")
        v.tippe("aufgeben-nein")
        self.assertTrue(v.js("zustand.laeuft"))
        v.tippe("aufgeben")
        v.tippe("aufgeben-ja")
        self.assertEqual(v.text("titel"), "Verloren · Aufgabe")
        self.pruefe_archiv("0-1", "aufgabe")

    def test_neue_partie_bewahrt_die_offene(self):
        self.partie(["e2e4", "e7e5"])
        v = self.oeffne()
        self.neue_partie()
        self.assertEqual(self.zuege(), [])
        v.warte(0.2)
        self.assertEqual(json.loads((self.daten / "partien").read_text())["ergebnis"], "*")


class Speicher(Basis):
    def test_schliessen_und_weiterspielen(self):
        self.oeffne()
        self.neue_partie()
        self.ziehe("e2", "e4")
        self.schliesse()            # der Computer rechnet noch
        self.assertEqual(self.lies("partie")["zuege"], ["e2e4"])
        v = self.weiter()
        self.warte_zuege(2)
        self.assertEqual(v.text("zug-1"), "e4")
        self.ziehe("g1", "f3")
        self.warte_zuege(4)

    def test_seite_verlassen_waehrend_der_computer_rechnet(self):
        self.partie(["e2e4"])
        v = self.weiter()
        v.tippe("zurueck")
        v.warte(1.5)
        self.assertEqual(len(self.zuege()), 1)
        v.tippe("start-weiterspielen")
        self.warte_zuege(2)

    def test_kaputte_dateien(self):
        for stand, partie in (("{kaputt", ""), ("null", "[]"), ('{"fassung":2}', '{"fassung":1,"zuege":5}'),
                              ('{"fassung":1,"wahl":{"stufe":99},"karten":[1,null,{"id":"x"}],"wertung":"hoch","themen":[],"gesehen":{}}',
                               '{"fassung":1,"nr":1,"stufe":1,"farbe":"w","startFen":"x","zuege":[],"ergebnis":"","grund":""}')):
            with self.subTest(stand=stand):
                (self.daten / "stand").write_text(stand)
                (self.daten / "partie").write_text(partie)
                v = self.oeffne()
                self.assertIsNone(v.suche("start-weiterspielen"))
                self.assertEqual(v.js("JSON.stringify(zustand.stand) === JSON.stringify(zustand.neuerStand())"), True)
                self.schliesse()

    def test_beschaedigte_zuege(self):
        self.partie(["e2e4", "e7e5", "e4e5", "quatsch"])
        self.weiter()
        self.assertEqual(self.zuege(), ["e2e4", "e7e5"])

    def test_grosser_stand_in_teilen(self):
        v = self.oeffne()
        v.js("""{
            const liste = [];
            for (let i = 0; i < 400; i++) liste.push({ id: "k" + i, fen: "Größe \\u{1F600} " + i, gut: ["e2e4"] });
            zustand.neueKarten(liste);
            zustand.neueKarten(liste);      // schon vorhandene kommen nicht doppelt
        }""")
        self.assertEqual(v.js("zustand.stand.karten.length"), 400)
        vorher = v.js("JSON.stringify(zustand.stand)")
        self.assertGreater(len(vorher), 16000)
        self.schliesse()
        v = self.oeffne()
        self.assertEqual(v.js("JSON.stringify(zustand.stand)"), vorher)

    def test_aufgaben_karten_und_themen(self):
        v = self.oeffne()
        v.js("zustand.setzeAnfangswertung(1400)")
        v.js("""zustand.ladeAufgaben(1400, liste => {
            zustand.objectName = zustand.werteAufgabe(liste[0], true) + " " + zustand.werteAufgabe(liste[1], false);
        })""")
        v.warte_bis(lambda: v.js("zustand.objectName") != "", was="Aufgaben geladen")
        plus, minus = map(int, v.js("zustand.objectName").split())
        self.assertGreater(plus, 0)
        self.assertLess(minus, 0)
        self.assertEqual(v.js("zustand.stand.wertung.wert"), 1400 + plus + minus)
        self.assertEqual(v.js("zustand.stand.karten.length"), 1)
        self.assertEqual(v.js("zustand.stand.gesehen.length"), 2)
        self.assertEqual(v.js("zustand.faelligeKarten().length"), 0)
        for _ in range(6):
            v.js("zustand.wiederhole(zustand.stand.karten[0].id, true)")
        self.assertEqual(v.js("zustand.stand.karten.length"), 0)

    def test_lektionen(self):
        v = self.oeffne()
        v.js("zustand.setzeLektion('a', 3, true)")
        v.js("zustand.setzeLektion('a', 1, false)")
        self.assertEqual(v.js("JSON.stringify(zustand.lektion('a'))"), '{"schritt":1,"fertig":true}')
        self.assertEqual(v.js("zustand.lektion('b').schritt"), 0)

    def test_archiv_in_teilen_und_auswertung(self):
        zeile = dict(fassung=1, stufe=3, farbe="w", ruecknahme=False, startFen=START, zuege=["e2e4", "e7e5"] * 40,
                     ergebnis="1-0", grund="matt")
        zeilen = [json.dumps(dict(zeile, nr=n)) for n in range(1, 101)]
        zeilen[50:50] = ["{kaputt", zeilen[0]]
        (self.daten / "partien").write_text("\n".join(zeilen) + "\n")
        v = self.oeffne()
        # Zwei Anfragen, dazwischen ein Seitenwechsel: nur die zweite bekommt Antwort.
        v.js("zustand.ladePartien(l => zustand.objectName += 'alt')")
        v.js("gehe('SeiteStart')")
        v.js("zustand.ladePartien(l => zustand.objectName += l.length + ':' + l[0].nr)")
        v.warte_bis(lambda: v.js("zustand.objectName") != "", was="Archiv")
        self.assertEqual(v.js("zustand.objectName"), "100:100")

        v.js("zustand.speichereAuswertung(100, { linien: 'x'.repeat(20000) })")
        v.js("zustand.ladeAuswertung(100, a => zustand.objectName = a.linien.length)")
        v.warte_bis(lambda: v.js("zustand.objectName") == "20000", was="Auswertung")
        v.js("zustand.ladeAuswertung(99, a => zustand.objectName = a === null)")
        v.warte_bis(lambda: v.js("zustand.objectName") == "true", was="fehlende Auswertung")

    def test_speicherfehler_wird_gemeldet(self):
        v = self.oeffne()
        shutil.rmtree(self.daten)
        self.daten.write_text("Datei statt Ordner")
        v.js("zustand.setzeAnfangswertung(800)")
        v.warte_bis(lambda: v.suche("meldung"), was="Meldung")
        self.daten.unlink()
        v.js("zustand.setzeAnfangswertung(800)")
        v.warte_bis(lambda: not v.suche("meldung"), was="Meldung verschwindet")


class Schachprogramm(Basis):
    def test_ausfall_wird_gemeldet(self):
        self.partie(["e2e4"])
        v = self.oeffne(engine="/usr/bin/false")
        v.tippe("start-weiterspielen")
        v.warte_bis(lambda: v.suche("meldung"), was="Meldung")
        self.assertIsNone(v.suche("wartet"))
        v.tippe("aufgeben")
        v.tippe("aufgeben-ja")
        self.assertEqual(v.text("titel"), "Verloren · Aufgabe")

    def test_absturz_mitten_im_zug(self):
        """Stirbt es einmal, spielt die Partie weiter."""
        merker = self.ordner / "merker"
        huelle = self.ordner / "engine"
        huelle.write_text(f"#!/bin/sh\nif [ ! -e '{merker}' ]; then touch '{merker}'; read a; read b; echo readyok; read c; exit 1; fi\n"
                          f"exec '{STOCKFISH}'\n")
        huelle.chmod(0o755)
        self.partie(["e2e4"])
        v = self.oeffne(engine=huelle)
        v.tippe("start-weiterspielen")
        self.warte_zuege(2)
        self.assertTrue(merker.exists())
        self.assertIsNone(v.suche("meldung"))


class Ressourcen(Basis):
    def test_alle_dateien_sind_eingetragen(self):
        app = WURZEL / "app"
        eingetragen = {e.text for e in ET.parse(app / "application.qrc").getroot().iter("file")}
        vorhanden = {str(d.relative_to(app)) for o in ("ui", "logik", "daten", "figuren")
                     for d in (app / o).rglob("*") if d.is_file() and not d.name.startswith(".")}
        self.assertEqual(vorhanden - eingetragen, set())

    def test_laden_aus_rcc_mit_zufaelligem_praefix(self):
        self.partie(["e2e4", "e7e5"])
        v = self.oeffne(rcc=baue_rcc(self.ordner / "resources.rcc"))
        self.assertTrue(v.js("Qt.resolvedUrl('.')").toString().startswith("qrc:/"))
        v.tippe("start-weiterspielen")
        self.ziehe("g1", "f3")
        self.warte_zuege(4)
        v.js("zustand.ladeAufgaben(800, l => zustand.objectName = l.length)")
        v.warte_bis(lambda: v.js("zustand.objectName") != "", was="Aufgaben aus der .rcc")
        self.assertGreater(int(v.js("zustand.objectName")), 100)


if __name__ == "__main__":
    unittest.main()
