"""Sicherung in der Oberfläche: .werkzeuge/venv/bin/python tests/sicherung_ui_test.py
Mit BILDER=<ordner> entstehen Bildschirmfotos."""
import json
import os
import shutil
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oberflaeche_test import START, Basis, baue_rcc  # noqa: E402
from vorschau import AppLoad  # noqa: E402

TAG = 86400000


class Sicherung(Basis):
    def setUp(self):
        super().setUp()
        self.dokumente = self.ordner / "dokumente"
        self.dokumente.mkdir()
        zeilen = [dict(fassung=1, nr=n, stufe=3, farbe="w", ruecknahme=False, startFen=START,
                       zuege=["e2e4", "e7e5"], ergebnis="1-0", grund="aufgabe") for n in range(1000, 1300)]
        self.partien = "".join(json.dumps(z) + "\n" for z in zeilen)
        (self.daten / "partien").write_text(self.partien)
        (self.daten / "pgn").write_text("[White \"Ich\"]\n\n1. e4 1-0\n– Läufer\n")
        self.stand(wertung=dict(wert=1234, zahl=9), lektionen=dict(bauer=dict(schritt=2, fertig=True)))

    def stand(self, **mehr):
        (self.daten / "stand").write_text(json.dumps(dict(fassung=1, **mehr)))

    def oeffne(self, **mehr):
        return super().oeffne(dokumente=self.dokumente, **mehr)

    def exporte(self):
        return list((self.daten / "export").glob("*.pdf")) if (self.daten / "export").exists() else []

    def zeit(self):
        return self.v.js("zustand.stand.sicherung ? zustand.stand.sicherung.zeit : 0")

    def foto(self, name):
        if os.environ.get("BILDER"):
            self.v.foto(Path(os.environ["BILDER"]) / (name + ".png"))

    def sichere(self):
        self.v.tippe("start-sicherung")
        self.v.tippe("sichern")
        self.v.warte_bis(lambda: not self.v.js("zustand.sichert"), was="Sicherung")

    def cloud(self, name="a"):
        """Spielt den Import des Tablets nach."""
        pdf, = self.exporte()
        shutil.copy(pdf, self.dokumente / f"{name}.pdf")
        (self.dokumente / f"{name}.metadata").write_text(
            '{\n    "deleted": false,\n    "parent": "",\n    "visibleName": "%s"\n}\n' % pdf.stem)

    def im_pdf(self):
        """(Zeit, Inhalte) der zuletzt geschriebenen Sicherung"""
        pdf, = self.exporte()
        kopf, rest = pdf.read_text().split("SCHACH-SICHERUNG 1 ")[1].split("\n", 1)
        zeit, laenge, _ = kopf.split()
        return int(zeit), json.loads(rest[:int(laenge)])

    def nach_dem_senden(self, tue):
        """Ruft tue(typ, inhalt) nach jeder Nachricht der Oberfläche; bei True geht danach keine mehr hinaus."""
        kanal = AppLoad.aktiv
        sende, zu = kanal._sende, []

        def neu(typ, inhalt):
            if typ < 0 or not zu:
                sende(typ, inhalt)
                if typ > 0 and tue(typ, inhalt):
                    zu.append(True)
        kanal._sende = neu

    def test_hin_und_zurueck(self):
        rcc = baue_rcc(self.ordner / "resources.rcc")
        self.partie(["d2d4"], ruecknahme=True)
        v = self.oeffne(rcc=rcc)
        self.foto("sicherung-start")
        self.sichere()
        self.assertGreater(self.zeit(), 0)
        self.foto("sicherung-seite")
        self.cloud()
        self.schliesse()

        shutil.rmtree(self.daten)     # Gerät zurückgesetzt
        self.daten.mkdir()
        v = self.oeffne(rcc=rcc)
        self.assertIsNone(v.suche("start-weiterspielen"))
        v.tippe("start-sicherung")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        self.assertIn("Partien: 300", v.text("fund"))
        self.foto("sicherung-fund")
        v.tippe("abbrechen")
        self.assertIsNone(v.suche("ersetzen"))
        self.assertFalse((self.daten / "partien").exists())
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        v.tippe("ersetzen")
        self.assertIsNotNone(v.suche("start-weiterspielen"))
        self.assertEqual(self.zuege(), ["d2d4"])
        self.assertEqual(v.js("zustand.stand.wertung.wert"), 1234)
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1299"), was="Archiv")
        self.schliesse()
        self.assertEqual((self.daten / "partien").read_text(), self.partien)
        self.assertIn("– Läufer", (self.daten / "pgn").read_text())
        self.assertTrue(self.lies("stand")["lektionen"]["bauer"]["fertig"])

    def test_aeltere(self):
        """Eine neue, fast leere Sicherung verdeckt die gute nicht."""
        v = self.oeffne()
        self.sichere()
        self.cloud("gut")
        self.schliesse()
        (self.daten / "partien").write_text("")
        (self.daten / "partien.alt").unlink(missing_ok=True)
        v = self.oeffne()
        self.sichere()
        self.cloud("leer")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        self.assertIn("Partien: 0", v.text("fund"))
        v.tippe("aeltere")
        v.warte_bis(lambda: "Partien: 300" in v.text("fund"), was="ältere")
        self.foto("sicherung-aeltere")
        v.tippe("aeltere")
        v.warte_bis(lambda: v.suche("aeltere") is None, was="keine weitere")
        self.assertIn("Partien: 300", v.text("fund"))
        v.tippe("ersetzen")
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1299"), was="Archiv")

    def test_lernstand_zuruecksetzen(self):
        karte = dict(id="p1000-3", stufe=0, faellig=0, fen=START, gut=["e2e4"])
        self.stand(wertung=dict(wert=1234, zahl=9), lektionen={"turm-laeufer-dame": dict(schritt=2, fertig=True)},
                   karten=[karte], themen=dict(fork=dict(richtig=1, falsch=2, letzte="100")), gesehen=["abc"],
                   wahl=dict(stufe=4, farbe="b", ruecknahme=True), sicherung=dict(zeit=time.time() * 1000))
        self.partie(["d2d4"])
        v = self.oeffne()
        vorher = self.lies("stand")
        self.assertEqual(v.suche("start-aufgaben").property("rechts"), "1 fällig")
        v.tippe("start-sicherung")
        v.tippe("zuruecksetzen")
        self.foto("zuruecksetzen")
        v.tippe("abbrechen")
        self.assertIsNone(v.suche("zuruecksetzen-ja"))
        self.assertEqual(v.js("zustand.stand.wertung.wert"), 1234)

        v.tippe("zurueckholen")     # die beiden Rückfragen stehen nie zugleich da
        v.warte_bis(lambda: v.suche("zurueckholen").property("rechts") == "Keine gefunden", was="Meldung")
        v.tippe("zuruecksetzen")
        self.assertEqual(v.suche("zurueckholen").property("rechts"), "")
        v.tippe("zuruecksetzen-ja")
        self.assertEqual(v.suche("start-aufgaben").property("rechts"), "")
        self.assertEqual(v.suche("start-lernen").property("rechts"), "Turm, Läufer und Dame")
        self.assertIsNotNone(v.suche("start-weiterspielen"))
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1299"), was="Archiv")
        self.schliesse()
        nachher = self.lies("stand")
        self.assertEqual({n: nachher[n] for n in ("wertung", "lektionen", "karten", "themen", "gesehen")},
                         dict(wertung=None, lektionen={}, karten=[], themen={}, gesehen=[]))
        for n in ("wahl", "sicherung"):
            self.assertEqual(nachher[n], vorher[n])
        self.assertEqual((self.daten / "partien").read_text(), self.partien)

        v = self.oeffne()           # die Anfangsstärke ist wieder frei wählbar
        v.tippe("start-aufgaben")
        self.assertEqual(v.js("zustand.stand.wertung"), None)
        self.foto("nach-zuruecksetzen")

    def test_kein_zuruecksetzen_waehrend_gesichert_wird(self):
        """Scheiterte die Sicherung danach, wäre der Lernstand sonst nirgends mehr."""
        self.stand(wertung=dict(wert=1234, zahl=9))
        v = self.oeffne()
        v.tippe("start-sicherung")
        v.js("zustand.sichert = true")
        v.tippe("zuruecksetzen")
        self.assertIsNone(v.suche("zuruecksetzen-ja"))
        v.js("zustand.sichert = false")
        v.tippe("zuruecksetzen")
        v.js("zustand.sichert = true")      # die selbsttätige beginnt bei offener Rückfrage
        v.tippe("zuruecksetzen-ja")
        self.assertEqual(v.js("zustand.stand.wertung.wert"), 1234)
        v.js("zustand.sichert = false")
        v.tippe("zuruecksetzen-ja")
        self.assertEqual(v.js("zustand.stand.wertung"), None)

    def test_beide_bretter(self):
        self.partie(["d2d4"])
        zweit = json.loads((self.daten / "partie").read_text()) | dict(nr=1001, stufe=0, drehen=True, zuege=["c2c4", "c7c5"])
        (self.daten / "zuzweit").write_text(json.dumps(zweit))
        v = self.oeffne()
        self.sichere()
        self.cloud()
        self.schliesse()
        shutil.rmtree(self.daten)
        self.daten.mkdir()
        v = self.oeffne()
        v.tippe("start-sicherung")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        v.tippe("ersetzen")
        self.assertIsNotNone(v.suche("start-weiterspielen"))
        v.tippe("start-zu-zweit")
        self.assertEqual(self.zuege(), ["c2c4", "c7c5"])
        self.schliesse()
        self.assertEqual(self.lies("zuzweit"), zweit)

    def test_sicherung_ohne_zweites_brett(self):
        """Fehlt es in der Sicherung, bleibt auch das hiesige nicht stehen."""
        self.partie(["d2d4"])
        v = self.oeffne()
        self.sichere()
        self.cloud()
        v.tippe("zurueck")
        v.tippe("start-spielen")
        v.tippe("zu-zweit")
        v.tippe("start")
        v.tippe("zurueck")
        self.assertIsNotNone(v.suche("start-zu-zweit"))
        v.tippe("start-sicherung")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        v.tippe("ersetzen")
        self.assertIsNone(v.suche("start-zu-zweit"))
        self.schliesse()
        v = self.oeffne()
        self.assertIsNone(v.suche("start-zu-zweit"))
        self.assertIsNotNone(v.suche("start-weiterspielen"))

    def test_keine_gefunden(self):
        v = self.oeffne()
        v.tippe("start-sicherung")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("zurueckholen").property("rechts") == "Keine gefunden", was="Meldung")
        self.assertIsNone(v.suche("ersetzen"))

    def test_import_gescheitert(self):
        v = self.oeffne()
        self.sichere()
        gut = self.zeit()
        v.js("zustand.dokumente.ohr.target.scheitert = true")
        v.tippe("sichern")
        v.warte_bis(lambda: v.suche("sichern").property("rechts") == "Fehlgeschlagen", was="Meldung")
        self.assertEqual(self.zeit(), gut)
        v.js("zustand.dokumente.ohr.target.scheitert = false")

    # ----- Ordner „reMattable“ -----

    def tablet(self, ausdruck):
        """Wertet etwas am Ersatz für die Dokumente des Tablets aus."""
        return self.v.js("Qt.createQmlObject('import QtQml; import xofm.libs.library; QtObject { property var i: DocumentImporter;"
                         " property var c: LibraryController }', zustand)." + ausdruck)

    def lege_ordner(self, kennung, oben=""):
        (self.dokumente / f"{kennung}.metadata").write_text(
            '{\n    "parent": "%s",\n    "type": "CollectionType",\n    "visibleName": "reMattable"\n}\n' % oben)

    def test_ordner_entsteht_beim_ersten_start(self):
        v = self.oeffne()
        v.warte_bis(lambda: v.js("zustand.stand.ordner"), was="Ordner")
        self.assertEqual(self.tablet("c.angelegt.join()"), "/reMattable")
        self.sichere()                                      # noch nicht auf der Platte: kein zweiter
        self.assertEqual(self.tablet("c.angelegt.length"), 1)
        self.assertEqual(self.tablet("i.ordner"), "neu-1")
        self.schliesse()
        self.assertTrue(self.lies("stand")["ordner"])
        self.assertEqual(self.lies("stand")["wertung"]["wert"], 1234)

        self.lege_ordner("echt")
        v = self.oeffne()
        self.sichere()
        self.assertEqual((self.tablet("c.angelegt.length"), self.tablet("i.ordner")), (0, "echt"))
        self.schliesse()

        self.lege_ordner("echt", oben="trash")                   # gelöscht: kommt nicht beim Öffnen wieder, erst mit einer Sicherung
        v = self.oeffne()
        v.warte(1)
        self.assertEqual(self.tablet("c.angelegt.length"), 0)
        self.sichere()
        self.assertEqual((self.tablet("c.angelegt.length"), self.tablet("i.ordner")), (1, "neu-1"))

    def test_vorhandener_ordner_wird_genommen(self):
        self.lege_ordner("cloud", oben="woanders")
        v = self.oeffne()
        v.warte_bis(lambda: v.js("zustand.stand.ordner"), was="Ordner")
        self.assertEqual(self.tablet("c.angelegt.length"), 0)
        v.tippe("start-sicherung")
        v.js("zustand.setzeLernstandZurueck()")
        self.assertTrue(v.js("zustand.stand.ordner"))

    def test_in_derselben_sitzung_geloescht(self):
        v = self.oeffne()
        v.warte_bis(lambda: v.js("zustand.stand.ordner"), was="Ordner")
        self.lege_ordner("neu-1")
        self.sichere()
        self.assertEqual(self.tablet("i.ordner"), "neu-1")
        (self.dokumente / "neu-1.metadata").unlink()
        v.tippe("sichern")
        v.warte_bis(lambda: self.tablet("c.angelegt.length") == 2, was="neuer Ordner")
        v.warte_bis(lambda: self.tablet("i.ordner") == "neu-2", was="Import")

    def test_verspaeteter_import_waehrend_der_ordnersuche(self):
        """Die Meldung der vorigen Sicherung beendet die neue nicht, bevor deren Import begonnen hat."""
        self.lege_ordner("echt")
        self.stand(ordner=True)
        v = self.oeffne()
        self.sichere()
        self.tablet("i.zuletzt = ''")
        self.nach_dem_senden(lambda typ, inhalt: typ == 7
                             and v.js("zustand.dokumente.melde(true, 'file:///Schach-Sicherung-2026-12-27.pdf')") and False)
        v.js("zustand.sichere()")
        v.warte_bis(lambda: not v.js("zustand.sichert"), was="zweite Sicherung")
        self.assertIn("Schach-Sicherung-", self.tablet("i.zuletzt"))

    def test_zurueckholen_behaelt_den_vermerk(self):
        self.stand(ordner=True)
        v = self.oeffne()
        v.js("zustand.stelleWiederHer({zeit: Date.now(), inhalte: {stand: JSON.stringify({fassung: 1})}})")
        self.assertTrue(v.js("zustand.stand.ordner"))
        self.assertGreater(self.zeit(), 0)

    def test_ohne_ordner_wird_trotzdem_gesichert(self):
        v = self.oeffne()
        v.warte_bis(lambda: v.js("zustand.stand.ordner"), was="Ordner")
        v.js("zustand.neuerOrdner = ({ id: '', zeit: 0 })")
        self.tablet("c.scheitert = true")
        self.sichere()
        self.assertGreater(self.zeit(), 0)
        self.assertEqual(self.tablet("i.ordner"), "")
        self.tablet("c.scheitert = false")

    def test_unlesbarer_stand_bleibt_beim_oeffnen(self):
        (self.daten / "stand").chmod(0)
        self.addCleanup(lambda: (self.daten / "stand").exists() and (self.daten / "stand").chmod(0o644))
        v = self.oeffne()
        v.warte(1)
        self.assertEqual((self.tablet("c.angelegt.length"), v.js("zustand.stand.ordner")), (0, False))
        self.schliesse()
        self.assertEqual([p.name for p in self.daten.glob("stand*")], ["stand"])

    def test_ohne_modul_des_tablets(self):
        ersatz = Path(__file__).resolve().parent.parent / "werkzeuge/ersatz"
        nur = self.ordner / "ersatz"
        shutil.copytree(ersatz / "net", nur / "net")
        self.erlaubt = ("xofm.libs.library",)
        v = self.oeffne(ersatz=nur)
        self.sichere()
        self.assertEqual(v.suche("sichern").property("rechts"), "Fehlgeschlagen")
        self.assertEqual(self.zeit(), 0)

    def test_von_selbst_erst_nach_14_tagen(self):
        jetzt = time.time() * 1000
        for alter, erwartet in ((None, 0), (13, 0), (15, 1)):
            with self.subTest(alter=alter):
                self.stand(**({} if alter is None else dict(sicherung=dict(zeit=jetzt - alter * TAG))))
                v = self.oeffne()
                v.warte(4)
                self.assertEqual(len(self.exporte()), erwartet)
                if erwartet:
                    v.warte_bis(lambda: self.zeit() >= jetzt, was="neue Sicherung")
                self.schliesse()

    def test_waehrend_das_archiv_laedt(self):
        v = self.oeffne()
        v.js("zustand.ladePartien(() => {})")
        v.js("zustand.sichere()")
        v.warte_bis(lambda: not v.js("zustand.sichert"), was="Sicherung")
        self.cloud()
        v.tippe("start-sicherung")
        v.tippe("zurueckholen")
        v.warte_bis(lambda: v.suche("ersetzen"), was="Fund")
        self.assertIn("Partien: 300", v.text("fund"))

    def test_archiv_oeffnen_waehrend_gesichert_wird(self):
        v = self.oeffne()
        v.js("zustand.sichere()")
        v.warte_bis(lambda: v.js("zustand.wartende.partien !== undefined"), was="Archiv wird geladen")
        v.js("zustand.ladePartien(() => {})")
        v.warte_bis(lambda: v.js("zustand.archiv !== null && !zustand.sichert"), was="Archiv und Sicherung")
        self.assertEqual(v.js("zustand.archiv.length"), 300)
        self.assertEqual(self.im_pdf()[1]["partien"], self.partien)

    def test_archiv_unlesbar(self):
        (self.daten / "partien").unlink()
        (self.daten / "partien").mkdir()
        v = self.oeffne()
        self.sichere()
        self.assertEqual(v.suche("sichern").property("rechts"), "Fehlgeschlagen")
        self.assertEqual(self.exporte(), [])    # keine Sicherung ohne Partien, sie gälte als neueste

    def test_zurueckholen_waehrend_gesichert_wird(self):
        v = self.oeffne()
        self.sichere()
        self.cloud()
        gut = self.im_pdf()
        v.js("zustand.setzeAnfangswertung(777)")
        v.js("zustand.haengeAn('partien', 'neu\\n')")
        v.js("zustand.sucheSicherung(0, s => { zustand.sichere(); zustand.stelleWiederHer(s); })")
        v.warte_bis(lambda: v.js("zustand.stand.wertung.wert") == 1234 and not v.js("zustand.sichert"), was="Zurückholen")
        v.warte(0.5)
        self.assertEqual(self.im_pdf(), gut)    # kein Gemisch aus altem Stand und zurückgeholtem Archiv
        self.assertEqual(self.zeit(), gut[0])
        self.assertEqual((self.daten / "partien").read_text(), self.partien)

    def test_verspaetete_antwort_gilt_nicht_der_naechsten(self):
        v = self.oeffne()
        melder = AppLoad.aktiv._melder
        self.nach_dem_senden(lambda typ, inhalt: typ == 5 and melder.setEnabled(False))
        v.js("zustand.sichere()")
        v.warte_bis(lambda: not melder.isEnabled(), was="Sicherung unterwegs")
        v.js("zustand.sicherungFertig(false)")      # Frist um
        v.js("zustand.setzeAnfangswertung(777)")
        del AppLoad.aktiv._sende
        v.js("zustand.sichere()")
        melder.setEnabled(True)
        v.warte_bis(lambda: not v.js("zustand.sichert"), was="zweite Sicherung")
        zeit, inhalte = self.im_pdf()
        self.assertEqual(json.loads(inhalte["stand"])["wertung"]["wert"], 777)
        self.assertEqual(self.zeit(), zeit)

    def test_verspaeteter_import_gilt_nicht_der_naechsten(self):
        v = self.oeffne()
        self.sichere()
        v.js("zustand.setzeAnfangswertung(777)")
        v.js("zustand.sichere()")
        v.js("zustand.dokumente.melde(true, 'file:///Schach-Sicherung-2026-12-27.pdf')")
        v.warte_bis(lambda: not v.js("zustand.sichert"), was="zweite Sicherung")
        zeit, inhalte = self.im_pdf()
        self.assertEqual(json.loads(inhalte["stand"])["wertung"]["wert"], 777)
        self.assertEqual(self.zeit(), zeit)

    def test_abbruch_beim_zurueckholen(self):
        v = self.oeffne()
        self.sichere()
        self.cloud()
        self.schliesse()
        alt = time.time() * 1000 - 15 * TAG

        def letzter_teil(inhalt):
            name, teil, von, _ = inhalt.split("\n", 3)
            return name if int(teil) == int(von) - 1 else None

        for datei in ("stand", "partie", "zuzweit", "partien", "pgn"):
            with self.subTest(abbruch_nach=datei):
                shutil.rmtree(self.daten)
                self.daten.mkdir()
                self.stand(wertung=dict(wert=777, zahl=1), sicherung=dict(zeit=alt), ordner=True)
                (self.daten / "partien").write_text("alt\n")
                v = self.oeffne()
                self.nach_dem_senden(lambda typ, inhalt: typ == 2 and letzter_teil(inhalt) == datei)
                v.js("zustand.sucheSicherung(0, s => zustand.stelleWiederHer(s))")
                v.warte_bis(lambda: v.js("zustand.stand.wertung.wert") == 1234, was="Zurückholen")
                self.schliesse()
                v = self.oeffne()
                v.warte(4)
                self.assertEqual(self.exporte(), [])    # die halbe Rückholung nie von selbst als neueste sichern
                self.schliesse()


if __name__ == "__main__":
    unittest.main()
