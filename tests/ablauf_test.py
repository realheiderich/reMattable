"""Unsanfte Bedienung: Doppeltippen, Abstürze, kaputte Dateien, Verlassen mittendrin.
.werkzeuge/venv/bin/python tests/ablauf_test.py"""
import json
import unittest

from lernen_ui_test import GRUNDREIHE, LernBasis, node
from oberflaeche_test import START

SCHAEFERMATT = "e2e4 e7e5 f1c4 b8c6 d1h5 g8f6 h5f7".split()
LEER = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
RUHIG = "r1bq1rk1/pppp1ppp/2n2n2/2b1p3/2B1P3/3P1N2/PPP2PPP/RNBQ1RK1 w - - 3 6"

# 80 Halbzüge ohne Ende und ohne Wiederholung
LANG = """
const R = require("./lade").lade("regeln");
let x = 5;
const zufall = () => (x = x * 48271 % 2147483647) / 2147483647;
const s = [R.ausFen(R.START)], z = [];
while (z.length < 80) {
    const hier = s[s.length - 1];
    const frei = R.legaleZuege(hier).filter(m => { const l = R.lage(s.concat([R.ziehe(hier, m)])); return !l.ende && !l.antrag; });
    const m = frei[Math.floor(zufall() * frei.length)];
    z.push(R.uci(m));
    s.push(R.ziehe(hier, m));
}
console.log(JSON.stringify(z));
"""


class Ablauf(LernBasis):
    def archiv(self, nr=1000, zuege=SCHAEFERMATT):
        p = dict(fassung=1, nr=nr, stufe=3, farbe="b", ruecknahme=False, startFen=START, zuege=zuege, ergebnis="1-0", grund="matt")
        (self.daten / "partien").write_text(json.dumps(p) + "\n")

    def karte(self, **mehr):
        """Eigener Fehler in ruhiger Stellung: Sxe5 war falsch, gut sind viele Züge, gemerkt nur zwei."""
        k = dict(id="p6-11", stufe=1, faellig=3, fen=RUHIG, gut=["h2h3", "a2a4"], wert=20, gespielt="f3e5", letzter="e8g8")
        k.update(mehr)
        return k

    def wiederhole(self, *karten, **mehr):
        self.stand(karten=list(karten))
        v = self.oeffne(**mehr)
        v.tippe("start-aufgaben")
        v.tippe("wiederholen")
        return v


class Doppeltippen(Ablauf):
    """Das zweite Tippen darf nichts auslösen, was auf der neuen Seite unter dem Finger liegt."""

    def test_startseite(self):
        self.archiv()
        v = self.oeffne()
        v.tippe("start-aufgaben", doppelt=True)
        self.assertIsNone(v.js("zustand.stand.wertung"))        # keine Anfangswertung gewählt
        v.tippe("anfang-1400", doppelt=True)
        self.assertEqual(v.text("wertung"), "1400")             # nicht gleich "Üben"
        v.tippe("zurueck")
        v.tippe("start-spielen", doppelt=True)
        self.assertTrue(v.suche("stufe-1").property("gewaehlt"))
        v.tippe("zurueck")
        v.tippe("start-partien", doppelt=True)
        self.assertEqual(v.text("titel"), "Partien")

    def test_sperre_ist_kurz(self):
        v = self.oeffne()
        v.tippe("start-spielen")
        self.assertTrue(v.js("(ruhe.running)"))
        v.warte(0.5)
        self.assertFalse(v.js("(ruhe.running)"))

    def test_partie(self):
        self.partie(["e2e4", "e7e5", "g1f3", "b8c6"], ruecknahme=True)
        v = self.weiter()
        v.tippe("zuruecknehmen", doppelt=True)
        self.assertEqual(len(self.zuege()), 2)
        v.tippe("aufgeben")
        v.tippe("aufgeben-ja", doppelt=True)
        self.assertEqual(v.text("titel"), "Verloren · Aufgabe")
        v.tippe("neue-partie", doppelt=True)
        self.assertEqual(v.text("titel"), "Neue Partie")

    def test_brett(self):
        self.partie(fen="8/4P2k/8/8/8/8/8/K7 w - - 0 1")
        v = self.weiter()
        v.tippe("feld-e7", doppelt=True)                        # bleibt gewählt
        v.tippe("feld-e8", doppelt=True)                        # wählt nicht gleich die Dame
        self.assertEqual(self.zuege(), [])
        self.assertIsNotNone(v.suche("umwandlung-n"))
        v.warte(0.3)
        v.tippe("umwandlung-r")
        self.assertEqual(self.zuege()[0], "e7e8r")

    def test_lektion(self):
        zeigen = dict(art="zeigen", text="a", fen=LEER)
        zug = dict(art="zug", text="b", fen="7k/8/8/3p3p/8/8/8/3R2K1 w - - 0 1", linie=[["d1d5"]], hinweis="c")
        self.lektion(zeigen, zeigen, zug, zeigen)
        self.v.tippe("weiter", doppelt=True)
        self.assertEqual(self.v.text("angabe"), "2/4")
        self.v.tippe("weiter", doppelt=True)
        self.spiele("d1a1")
        self.spiele("d1b1")
        self.v.tippe("loesung", doppelt=True)
        self.assertEqual((self.v.text("angabe"), self.figur("d5")), ("3/4", "R"))

    def test_aufgabe(self):
        self.stand()
        v = self.oeffne()
        v.js("gehe('SeiteAufgabe', {modus: 'thema', thema: 'mateIn1'})")
        self.warte_status("dran")
        self.spiele(self.waehle_falsch(self.brett("linie")[0]))
        v.tippe("loesung", doppelt=True)
        self.assertEqual(self.status(), "Lösung")               # nicht gleich die nächste Aufgabe


class Partie(Ablauf):
    def test_zugliste_nach_weiterspielen_und_ruecknahme(self):
        zuege = node(LANG)
        self.partie(zuege, ruecknahme=True)
        v = self.weiter()
        for zahl in range(78, 46, -2):
            v.tippe("zuruecknehmen")
            self.assertEqual(len(self.zuege()), zahl)
            erster = max(0, -(-zahl // 12) - 2) * 12 + 1
            self.assertEqual([n for n in range(erster, zahl + 1) if not v.text(f"zug-{n}")], [])

    def test_schwarz_mit_ruecknahme(self):
        self.partie(farbe="b", ruecknahme=True, stufe=2)
        v = self.weiter()
        self.assertIsNone(v.suche("zuruecknehmen"))
        self.warte_zuege(1)
        self.assertIsNone(v.suche("zuruecknehmen"))             # der erste Zug gehört dem Computer
        self.ziehe("e7", "e5")
        v.tippe("zuruecknehmen")                                # mitten in der Suche
        self.assertEqual(len(self.zuege()), 1)
        self.ziehe("c7", "c5")                                  # sofort anders weiter
        self.warte_zuege(3)
        self.assertEqual(self.zuege()[1], "c7c5")
        v.tippe("zuruecknehmen")
        self.assertEqual((len(self.zuege()), self.figur("c7")), (1, "p"))
        v.warte(1.2)
        self.assertEqual(len(self.zuege()), 1)                  # keine verspätete Antwort

    def test_50_zuege_auf_antrag(self):
        self.partie(fen="7k/8/8/8/8/8/R7/K7 w - - 98 80", stufe=1)
        v = self.weiter()
        self.assertIsNone(v.suche("remis"))
        self.ziehe("a2", "b2")
        self.assertIsNone(v.suche("remis"))
        self.warte_zuege(2)
        v.tippe("remis")
        self.assertEqual(v.text("titel"), "Remis · 50-Züge-Regel")

    def test_75_zuege_von_selbst(self):
        self.partie(fen="7k/8/8/8/8/8/R7/K7 w - - 147 120", stufe=1)
        v = self.weiter()
        self.ziehe("a2", "b2")
        self.warte_zuege(2)
        self.assertTrue(v.js("zustand.laeuft"))
        self.ziehe("b2", "c2")
        self.assertEqual(v.text("titel"), "Remis · 75-Züge-Regel")


class Abstuerze(Ablauf):
    def test_partie(self):
        self.partie(["e2e4"])
        v = self.weiter()
        v.warte(0.3)
        v.toete_schachprogramm()
        self.warte_zuege(2)
        v.toete_schachprogramm()                                # während der Mensch am Zug ist
        self.ziehe("d2", "d4")
        self.warte_zuege(4)
        self.assertIsNone(v.suche("meldung"))

    def test_dreimal_in_einer_suche(self):
        """Dann gibt die App auf, sagt es und spielt nach dem nächsten Verbinden weiter."""
        self.partie(["e2e4"], stufe=12)
        v = self.weiter()
        for _ in range(3):
            v.warte_bis(v.schachprogramm, was="Schachprogramm läuft")
            v.warte(0.2)
            v.toete_schachprogramm()
        v.warte_bis(lambda: v.suche("meldung"), was="Meldung")
        v.warte(1)
        self.assertIsNotNone(v.suche("meldung"))
        self.assertIsNone(v.suche("wartet"))
        v.melde_oberflaeche()
        self.warte_zuege(2)
        self.assertIsNone(v.suche("meldung"))
        v.warte(2.5)
        self.assertEqual(len(self.zuege()), 2)                  # nur eine Antwort

    def test_auswertung(self):
        """Verlassen, wiederkommen und Absturz: jede Bewertung gehört zu ihrer Stellung."""
        self.archiv()
        v = self.oeffne()
        v.tippe("start-partien")
        for i in range(6):
            v.warte_bis(lambda: v.suche("partie-1000"), was="Liste")
            v.tippe("partie-1000")
            v.warte(0.05 * i)
            if i == 3:
                v.toete_schachprogramm()
            v.tippe("zurueck")
        v.tippe("partie-1000")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung")
        v.warte(0.2)
        werte = [e[0] for e in self.lies("auswertung-1000")["stellungen"]]
        self.assertEqual(werte[6:], ["m1", "w"])
        for w in werte[:6]:
            self.assertLess(abs(w), 200, werte)

    def test_ausspielen(self):
        self.lektion(dict(art="ausspielen", text="Los.", fen="4k3/8/8/8/8/8/P7/4K3 b - - 0 1", seite="w", ziel="umwandlung", zuege=20))
        self.v.warte(0.3)
        self.v.toete_schachprogramm()
        self.warte_status("frei")
        self.assertNotEqual(self.figur("e8"), "k")


class EigeneFehler(Ablauf):
    def test_auch_andere_gute_zuege_gelten(self):
        v = self.wiederhole(self.karte())
        self.assertEqual(self.brett("letzter"), "e8g8")
        self.spiele("c2c3")                                     # gut, steht aber nicht auf der Karte
        self.assertEqual(self.brett("status"), "prueft")
        self.assertIsNotNone(v.suche("wartet"))
        self.warte_status("geloest")
        self.assertEqual(self.figur("c3"), "P")
        self.assertEqual(v.js("zustand.stand.karten[0].stufe"), 2)

    def test_schlechte_zuege_gelten_nicht(self):
        v = self.wiederhole(self.karte())
        self.spiele("f3e5")                                     # derselbe Fehler noch einmal
        self.assertEqual(self.status(), "Falsch")
        self.assertEqual(v.js("zustand.stand.karten[0].stufe"), 0)
        self.spiele("c4a6")                                     # stellt den Läufer ein
        self.assertEqual(self.brett("status"), "prueft")
        self.warte_status("dran")
        self.assertEqual((self.status(), self.figur("c4"), self.brett("fehler")), ("Falsch", "B", 2))

    def test_ohne_schachprogramm_kein_urteil(self):
        v = self.wiederhole(self.karte(), engine="/usr/bin/false")
        v.warte_bis(lambda: v.suche("meldung"), was="Meldung")
        self.spiele("c2c3")
        self.warte_status("dran")
        self.assertEqual(self.brett("fehler"), 0)
        self.assertEqual(v.js("zustand.stand.karten[0].stufe"), 1)
        self.spiele("h2h3")
        self.assertEqual(self.status(), "Gelöst")

    def test_verlassen_waehrend_der_pruefung(self):
        v = self.wiederhole(self.karte())
        self.spiele("c2c3")
        v.tippe("zurueck")
        v.warte(1.5)
        self.assertEqual(v.js("zustand.stand.karten[0].stufe"), 1)  # nicht beantwortet
        v.tippe("wiederholen")
        self.spiele("h2h3")
        self.assertEqual(self.status(), "Gelöst")


class Lernfortschritt(Ablauf):
    def test_sofort_schliessen(self):
        self.stand()
        v = self.oeffne()
        v.js("gehe('SeiteAufgabe', {modus: 'ueben'})")
        self.warte_status("dran")
        self.spiele(self.waehle_falsch(self.brett("linie")[0]))
        self.schliesse()
        s = self.lies("stand")
        self.assertEqual((s["wertung"]["zahl"], len(s["karten"]), len(s["gesehen"])), (1, 1, 1))

    def test_wiederholen_am_selben_tag(self):
        matt = dict(id="matt", stufe=0, faellig=1, fen=GRUNDREIHE, zuege=["h8g8", "e1e8"], wertung=800, themen=["mateIn1"])
        v = self.wiederhole(matt)
        self.warte_status("dran")
        self.spiele("d1a1")
        self.spiele("e1e8")
        self.assertEqual(self.status(), "Gelöst")
        v.tippe("weiter")
        self.assertEqual(v.suche("wiederholen").property("rechts"), "0")
        v.tippe("wiederholen")
        self.assertIsNotNone(v.suche("wiederholen"))            # heute nichts mehr
        self.schliesse()
        v = self.oeffne()
        self.assertEqual(v.js("zustand.faelligeKarten().length"), 0)
        self.assertEqual(v.js("zustand.stand.karten.map(k => k.id + k.stufe).join()"), "matt0")

    def test_kaputte_karten(self):
        self.stand(karten=[self.karte(id="fen", fen="kaputt"), self.karte(id="leer", gut=[]), self.karte(id="ohne", gut=None),
                           self.karte(id="heil", faellig=9)],
                   lektionen={"a": {"schritt": -3}, "b": {"schritt": 2}})
        v = self.oeffne()
        self.assertEqual(v.js("Object.keys(zustand.stand.lektionen).join()"), "b")
        v.tippe("start-aufgaben")
        v.tippe("wiederholen")
        self.assertEqual((v.text("angabe"), self.brett("status")), ("Noch 1", "dran"))
        self.assertEqual(v.js("zustand.stand.karten.map(k => k.id).join()"), "heil")

    def test_unlesbarer_stand_bleibt_erhalten(self):
        for alt in ('{"fassung":2,"wichtig":1}', '{"fassung":1,"karten":[{"id":"abc'):
            with self.subTest(alt=alt):
                (self.daten / "stand").write_text(alt)
                v = self.oeffne()
                for wert in (600, 800, 1400):
                    v.js(f"zustand.setzeAnfangswertung({wert})")
                self.schliesse()
                self.assertEqual((self.daten / "stand-unlesbar").read_text(), alt)
                self.assertEqual(self.lies("stand")["wertung"]["wert"], 1400)

    def test_speicherfehler_bleibt_stehen(self):
        """Das Archiv lässt sich nicht schreiben, die Partie danach schon: die Meldung darf nicht verschwinden."""
        self.partie(["e2e4", "e7e5"])
        (self.daten / "partien").mkdir()
        v = self.weiter()
        v.tippe("aufgeben")
        v.tippe("aufgeben-ja")
        v.warte(0.5)
        self.assertEqual(v.js("zustand.meldung"), "Speichern fehlgeschlagen")

    def test_kaputte_auswertung(self):
        self.archiv()
        (self.daten / "auswertung-1000").write_text('{"fassung":1,"zuege":"' + " ".join(SCHAEFERMATT) + '","stellungen":[[20,"e2e4",[]],[5]]}')
        v = self.oeffne()
        v.tippe("start-partien")
        v.warte_bis(lambda: v.suche("partie-1000"), was="Liste")
        v.tippe("partie-1000")
        v.warte_bis(lambda: v.suche("ansehen"), 60, "Auswertung")


if __name__ == "__main__":
    unittest.main()
