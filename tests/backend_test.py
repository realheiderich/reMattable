#!/usr/bin/env python3
"""Tests für backend/entry.c am Mac: python3 tests/backend_test.py"""
import itertools
import os
import select
import shutil
import signal
import socket
import struct
import subprocess
import tempfile
import time
import unittest
import zlib

HIER = os.path.dirname(os.path.abspath(__file__))
QUELLE = os.path.join(HIER, "..", "backend", "entry.c")
ENGINE = os.path.join(HIER, "falsche_engine.py")
STOCKFISH = os.path.join(HIER, "..", ".werkzeuge", "sf-mac", "stockfish", "stockfish-macos-universal")
BAU = None


def setUpModule():
    global BAU
    BAU = tempfile.mkdtemp(prefix="entry-bau-")
    subprocess.run(
        ["clang", "-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-g",
         "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-DTEST_FD",
         QUELLE, "-o", os.path.join(BAU, "entry")], check=True)


def tearDownModule():
    shutil.rmtree(BAU)


def lebt(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class Basis(unittest.TestCase):
    umgebung = {}

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="entry-test-")
        self.daten = os.path.join(self.ordner, "tief", "schach")
        self.pids = os.path.join(self.ordner, "pids")
        self.sock, fern = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        for o in (socket.SO_SNDBUF, socket.SO_RCVBUF):
            self.sock.setsockopt(socket.SOL_SOCKET, o, 256 * 1024)
            fern.setsockopt(socket.SOL_SOCKET, o, 256 * 1024)
        self.sock.settimeout(10)
        env = dict(os.environ, SCHACH_ENGINE=ENGINE, SCHACH_DATEN=self.daten, FALSCH_PIDS=self.pids)
        env.update(self.umgebung)
        self.fehlerlog = open(os.path.join(self.ordner, "stderr"), "w+")
        self.p = subprocess.Popen([os.path.join(BAU, "entry"), f"fd:{fern.fileno()}"],
                                  pass_fds=[fern.fileno()], env=env, stderr=self.fehlerlog)
        fern.close()

    def tearDown(self):
        if self.p.poll() is None:
            try:
                self.schicke(-1, "")
                self.p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self.p.kill()
                self.p.wait()
                self.fail("entry ließ sich nicht beenden")
        self.sock.close()
        self.fehlerlog.seek(0)
        log = self.fehlerlog.read()
        self.fehlerlog.close()
        self.assertEqual(self.p.returncode, 0, log)
        self.assertNotIn("runtime error", log)
        self.assertNotIn("AddressSanitizer", log)
        verwaist = [p for p in self.engine_pids() if lebt(p)]
        self.assertEqual(verwaist, [], "verwaiste Engine-Prozesse")
        shutil.rmtree(self.ordner)

    # ----- Hilfen -----

    def engine_pids(self):
        if not os.path.exists(self.pids):
            return []
        with open(self.pids) as f:
            return [int(z) for z in f.read().split()]

    def schicke(self, typ, inhalt):
        if isinstance(inhalt, str):
            inhalt = inhalt.encode()
        self.sock.send(struct.pack("=ii", typ, len(inhalt)))
        self.sock.send(inhalt)

    def empfange(self):
        kopf = self.sock.recv(100)
        self.assertEqual(len(kopf), 8)
        typ, laenge = struct.unpack("=ii", kopf)
        inhalt = self.sock.recv(65536)
        self.assertEqual(len(inhalt), laenge)
        self.assertTrue(0 < laenge < 32768, laenge)
        return typ, inhalt.decode()

    def nichts_mehr(self, dauer=0.3):
        self.assertEqual(select.select([self.sock], [], [], dauer)[0], [])

    def hallo(self):
        self.schicke(-2, "")
        self.assertEqual(self.empfange(), (100, "bereit"))

    def engine_bis(self, ende):
        """Sammelt 101-Nachrichten, bis eine Zeile mit `ende` beginnt."""
        nachrichten = []
        while True:
            typ, text = self.empfange()
            self.assertEqual(typ, 101, text)
            self.assertTrue(text.endswith("\n"))
            nachrichten.append(text)
            if any(z.startswith(ende) for z in text.split("\n")):
                return nachrichten


class Engine(Basis):
    def test_hallo_mehrfach(self):
        self.hallo()
        self.hallo()
        self.schicke(1, "uci\nisready\n")
        zeilen = "".join(self.engine_bis("readyok")).split("\n")
        self.assertEqual(zeilen, ["id name Falsch", "uciok", "readyok", ""])
        self.assertEqual(len(self.engine_pids()), 1)

    def test_zeile_ohne_umbruch(self):
        self.hallo()
        self.schicke(1, "isready")
        self.assertEqual(self.empfange(), (101, "readyok\n"))

    def test_buendelung(self):
        self.hallo()
        self.schicke(1, "setoption name MultiPV value 3\ngo nodes 1\n")
        n = self.engine_bis("bestmove")
        self.assertEqual(len(n), 1)
        self.assertEqual(n[0].split("\n"), [
            f"info depth 2 multipv {i} score cp {i} nodes 10 pv e2e4 e2e4 e2e4" for i in (1, 2, 3)
        ] + ["bestmove e2e4 ponder e7e5", ""])
        # Nichts bleibt für die nächste Suche liegen.
        self.schicke(1, "setoption name MultiPV value 1\ngo nodes 1\n")
        self.assertEqual(len(self.engine_bis("bestmove")[0].split("\n")), 3)

    def test_viele_lange_zeilen_werden_geteilt(self):
        self.hallo()
        self.schicke(1, "setoption name MultiPV value 218\ngo lang 250\n")
        n = self.engine_bis("bestmove")
        self.assertGreater(len(n), 5)
        zeilen = "".join(n).split("\n")[:-1]
        self.assertEqual(len(zeilen), 219)
        for i, z in enumerate(zeilen[:-1], 1):
            self.assertTrue(z.startswith(f"info depth 2 multipv {i} "), z[:40])
            self.assertTrue(z.endswith("e2e4"))
            self.assertEqual(z.count("e2e4"), 250)
        self.assertEqual(n[-1].split("\n")[-2], "bestmove e2e4 ponder e7e5")

    def test_ueberlange_zeile_wird_verworfen(self):
        self.hallo()
        self.schicke(1, "riesig\n")
        self.assertEqual("".join(self.engine_bis("danach")), "danach\n")

    def test_langsame_oberflaeche(self):
        self.hallo()
        befehle = "setoption name MultiPV value 218\n" + "go lang 250\n" * 12
        self.schicke(1, befehle)
        time.sleep(1.5)     # Stau über die Lesegrenze hinaus
        zeilen = []
        while zeilen.count("bestmove e2e4 ponder e7e5") < 12:
            zeilen += self.engine_bis("")[0].split("\n")[:-1]
        self.assertEqual(len(zeilen), 12 * 219)

    def test_absturz_und_neustart(self):
        self.hallo()
        for nr in range(1, 4):
            self.schicke(1, "absturz\n")
            self.assertEqual(self.empfange(), (104, "neu"), nr)
            self.schicke(1, "isready\n")
            self.assertEqual(self.empfange(), (101, "readyok\n"))
        # Der vierte Absturz innerhalb von 60 s: Schluss.
        self.schicke(1, "absturz\n")
        self.assertEqual(self.empfange(), (104, "aus"))
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (104, "aus"))
        self.assertEqual(len(self.engine_pids()), 4)
        # Neue Oberfläche: ein weiterer Versuch.
        self.hallo()
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))

    def test_oberflaeche_weg(self):
        self.hallo()
        self.schicke(1, "isready\n")
        self.empfange()
        erste = self.engine_pids()[0]
        self.schicke(-3, "1")
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))
        self.schicke(-3, "0")
        self.schicke(3, "da")      # entry läuft weiter
        self.assertEqual(self.empfange(), (103, "da\n0\n0\n"))
        self.assertFalse(lebt(erste))
        self.assertIsNone(self.p.poll())
        self.nichts_mehr()
        self.hallo()
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))
        self.assertEqual(len(self.engine_pids()), 2)

    def test_viel_in_beide_richtungen(self):
        # Mehr, als in die Leitungen passt: keine Seite darf auf die andere warten.
        self.hallo()
        self.schicke(1, "setoption name MultiPV value 218\n" + "go lang 250\n" * 3)
        for _ in range(5):
            self.schicke(1, "isready\n" * 5000)
            time.sleep(0.05)
        zeilen = []
        while zeilen.count("readyok") < 25000:
            zeilen += self.engine_bis("")[0].split("\n")[:-1]
        self.assertEqual(len(zeilen), 3 * 219 + 25000)

    def test_engine_liest_nicht_mehr(self):
        # Befehle dürfen nicht still verschwinden, sonst wartet die Oberfläche ewig.
        self.hallo()
        self.schicke(1, "taub\n")
        self.assertEqual(self.empfange(), (101, "taub\n"))
        for _ in range(12):
            self.schicke(1, "x" * 39999 + "\n")
            time.sleep(0.01)
        self.assertEqual(self.empfange(), (104, "neu"))
        self.assertFalse(lebt(self.engine_pids()[0]))
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))

    def test_absturz_mitten_in_der_suche(self):
        self.hallo()
        self.schicke(1, "halb\n")
        self.assertEqual(self.empfange(), (104, "neu"))
        self.schicke(1, "go nodes 1\n")
        self.assertEqual(self.empfange(), (101, "info depth 2 multipv 1 score cp 1 nodes 10 pv e2e4 e2e4 e2e4\n"
                                                "bestmove e2e4 ponder e7e5\n"))

    def test_systemnachrichten_in_jeder_reihenfolge(self):
        da, weg, eine_weg = (-2, ""), (-3, "0"), (-3, "1")
        laeuft = False
        for folge in itertools.product((da, weg, eine_weg), repeat=3):
            for typ, inhalt in folge:
                self.schicke(typ, inhalt)
                if typ == -2:
                    self.assertEqual(self.empfange(), (100, "bereit"), folge)
                    laeuft = True
                elif inhalt == "0":
                    laeuft = False
            self.schicke(1, "isready\n")
            self.assertEqual(self.empfange(), (101, "readyok\n") if laeuft else (104, "aus"), folge)

    def stur(self):
        self.hallo()
        self.schicke(1, "stur\n")
        self.assertEqual(self.empfange(), (101, "stur\n"))

    def test_beenden_auch_bei_sturer_engine(self):
        self.stur()
        start = time.monotonic()
        self.schicke(-1, "")
        self.p.wait(5)
        self.assertGreaterEqual(time.monotonic() - start, 0.45)

    def test_beim_ausschalten_erst_mit_der_verbindung(self):
        """Das System beendet alle zugleich: Sterben entry oder Engine dabei zuerst, stürzt die Tablet-Oberfläche ab."""
        self.hallo()
        self.schicke(1, "isready\n")
        self.empfange()
        for p in [self.p.pid] + self.engine_pids():
            os.kill(p, signal.SIGTERM)
        self.nichts_mehr()
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))
        self.assertEqual(len(self.engine_pids()), 1)
        self.sock.close()
        self.p.wait(5)

    def test_signal_zum_aufspielen(self):
        """AppLoad darf es nicht für einen Absturz halten (Rückgabe 0 prüft tearDown)."""
        self.hallo()
        self.schicke(1, "isready\n")
        self.empfange()
        self.p.send_signal(signal.SIGUSR1)
        self.p.wait(5)
        bis = time.monotonic() + 5
        while any(lebt(p) for p in self.engine_pids()) and time.monotonic() < bis:
            time.sleep(0.02)

    def test_verbindungsende_leeres_paket(self):
        self.stur()
        self.sock.send(b"")
        self.p.wait(5)

    def test_verbindungsende_im_leerlauf(self):
        # Der Datagramm-Socket am Mac weckt niemanden, wenn die Gegenseite verschwindet.
        self.hallo()
        self.sock.close()
        self.p.wait(5)

    def test_verbindungsende_beim_senden(self):
        self.hallo()
        self.schicke(1, "spaet\n")
        self.sock.close()
        self.p.wait(5)

    def test_leere_nachrichten_und_unfug(self):
        self.hallo()
        for typ in (1, 2, 3, 4, -3, 77):
            self.schicke(typ, "")
        self.assertEqual(self.empfange(), (102, "\nfehler"))     # leeres Speichern
        self.assertEqual(self.empfange(), (103, "\n0\n0\n"))     # leeres Laden
        self.assertEqual(self.empfange(), (102, "\nfehler"))     # leeres Anhängen
        self.sock.send(b"xyz")      # kein Kopf
        self.schicke(1, "isready\n")
        self.assertEqual(self.empfange(), (101, "readyok\n"))


class EngineStirbtSofort(Basis):
    umgebung = {"FALSCH_MODUS": "stirbt"}

    def test_begrenzung(self):
        self.hallo()
        self.assertEqual([self.empfange() for _ in range(4)], [(104, "neu")] * 3 + [(104, "aus")])
        self.nichts_mehr()
        self.assertEqual(len(self.engine_pids()), 4)


class EngineFehlt(Basis):
    umgebung = {"SCHACH_ENGINE": "/gibt/es/nicht"}

    def test_aus(self):
        self.hallo()
        self.assertEqual([self.empfange() for _ in range(4)], [(104, "neu")] * 3 + [(104, "aus")])
        self.nichts_mehr()


@unittest.skipUnless(os.path.exists(STOCKFISH), "kein Stockfish für den Mac da")
class EchteEngine(Basis):
    umgebung = {"SCHACH_ENGINE": STOCKFISH}

    def test_suche_neustart_und_beenden(self):
        self.hallo()
        self.schicke(1, "setoption name MultiPV value 256\nposition startpos moves e2e4\ngo nodes 20000\n")
        zeilen = "".join(self.engine_bis("bestmove")).split("\n")[:-1]
        infos = [z for z in zeilen if " multipv " in z]
        self.assertEqual([z.split(" multipv ")[1].split()[0] for z in infos], [str(i) for i in range(1, 21)])
        self.assertTrue(zeilen[-1].startswith("bestmove "))
        # Bei einem unmöglichen Zug beendet sich Stockfish.
        self.schicke(1, "position startpos moves e2e5\ngo nodes 100\n")
        typ = 101
        while typ == 101:
            typ, text = self.empfange()
        self.assertEqual((typ, text), (104, "neu"))
        self.schicke(1, "go infinite\n")
        time.sleep(0.3)
        start = time.monotonic()
        self.schicke(-1, "")
        self.p.wait(5)
        self.assertLess(time.monotonic() - start, 0.45)     # ohne Gewalt


class Ablage(Basis):
    def speichere(self, name, teile):
        for i, t in enumerate(teile):
            self.schicke(2, f"{name}\n{i}\n{len(teile)}\n{t}")

    def lade(self, name):
        teile = []
        while True:
            self.schicke(3, name) if not teile else None
            typ, text = self.empfange()
            self.assertEqual(typ, 103)
            n, teil, von, inhalt = text.split("\n", 3)
            self.assertEqual(n, name)
            if von == "0":
                return None
            self.assertEqual(int(teil), len(teile))
            self.assertLessEqual(len(inhalt.encode()), 8000)
            teile.append(inhalt)
            if len(teile) == int(von):
                return "".join(teile)

    def datei(self, name):
        with open(os.path.join(self.daten, name), encoding="utf-8") as f:
            return f.read()

    def test_speichern_und_laden_in_teilen(self):
        self.assertIsNone(self.lade("stand"))
        teile = ["Läufer schlägt Dame ♞\n" * 300, "€" * 2000, "😀ö" * 1000, ""]
        self.speichere("stand", teile)
        self.assertEqual(self.empfange(), (102, "stand"))
        self.assertEqual(self.lade("stand"), "".join(teile))
        self.assertEqual(self.datei("stand"), "".join(teile))
        self.nichts_mehr()

    def test_teilgrenzen(self):
        # Jede Verschiebung der Grenze innerhalb eines 4-Byte-Zeichens
        for versatz in range(4):
            text = "a" * versatz + "😀" * 4100
            self.speichere("x", [text])
            self.empfange()
            self.assertEqual(self.lade("x"), text)

    def test_leere_datei(self):
        self.speichere("leer", [""])
        self.assertEqual(self.empfange(), (102, "leer"))
        self.assertEqual(self.lade("leer"), "")

    def test_leere_datei_nach_schaden(self):
        self.speichere("s", ["eins"])
        self.empfange()
        self.speichere("s", ["zwei"])
        self.empfange()
        open(os.path.join(self.daten, "s"), "w").close()
        self.assertEqual(self.lade("s"), "eins")

    def test_rueckfall_auf_alt(self):
        for inhalt in ("eins", "zwei"):
            self.speichere("s", [inhalt])
            self.assertEqual(self.empfange(), (102, "s"))
        self.assertEqual(self.datei("s.alt"), "eins")
        self.assertEqual(self.lade("s"), "zwei")
        os.remove(os.path.join(self.daten, "s"))
        self.assertEqual(self.lade("s"), "eins")
        self.assertEqual(sorted(os.listdir(self.daten)), ["s.alt"])

    def test_anhaengen(self):
        self.schicke(4, "archiv\n1. e4\n")
        self.assertEqual(self.empfange(), (102, "archiv"))
        self.schicke(4, "archiv\n1. d4 ü\n")
        self.assertEqual(self.empfange(), (102, "archiv"))
        self.assertEqual(self.lade("archiv"), "1. e4\n1. d4 ü\n")
        self.assertEqual(self.datei("archiv.alt"), "1. e4\n")

    def test_grosses_archiv(self):
        os.makedirs(self.daten)
        text = "Partie\n" * 400000      # 2,8 MB, mehr als die Lesegrenze
        with open(os.path.join(self.daten, "archiv"), "w") as f:
            f.write(text)
        self.assertEqual(self.lade("archiv"), text)
        self.schicke(4, "archiv\n" + "x" * 100000)
        self.assertEqual(self.empfange(), (102, "archiv"))

    def test_anhaengen_nie_an_alte_fassung(self):
        # Das Archiv ist da, aber nicht lesbar (hier: zu groß): nicht mit der vorigen Fassung weitermachen.
        os.makedirs(self.daten)
        gross = "x" * (4 * 1024 * 1024 + 1)
        for name, inhalt in (("archiv", gross), ("archiv.alt", "alt\n")):
            with open(os.path.join(self.daten, name), "w") as f:
                f.write(inhalt)
        self.schicke(4, "archiv\nneu\n")
        self.assertEqual(self.empfange(), (102, "archiv\nfehler"))
        self.assertEqual(self.datei("archiv.alt"), "alt\n")
        self.assertEqual(len(self.datei("archiv")), len(gross))

    def test_anhaengen_an_leere_datei_nach_schaden(self):
        os.makedirs(self.daten)
        for name, inhalt in (("archiv", ""), ("archiv.alt", "1\n2\n")):
            with open(os.path.join(self.daten, name), "w") as f:
                f.write(inhalt)
        self.schicke(4, "archiv\n3\n")
        self.assertEqual(self.empfange(), (102, "archiv"))
        self.assertEqual(self.lade("archiv"), "1\n2\n3\n")

    def test_unlesbar_ist_nicht_fehlend(self):
        os.makedirs(os.path.join(self.daten, "archiv"))
        for name, antwort in (("fehlt", "fehlt\n0\n0\n"), ("archiv", "archiv\n0\n0\nfehler")):
            self.schicke(3, name)
            self.assertEqual(self.empfange(), (103, antwort))

    def test_anhaengen_nach_abbruch_zwischen_den_umbenennungen(self):
        os.makedirs(self.daten)
        with open(os.path.join(self.daten, "archiv.alt"), "w") as f:
            f.write("1\n")
        with open(os.path.join(self.daten, "archiv.neu"), "w") as f:
            f.write("Rest eines abgebrochenen Speicherns")
        self.schicke(4, "archiv\n2\n")
        self.assertEqual(self.empfange(), (102, "archiv"))
        self.assertEqual(self.datei("archiv"), "1\n2\n")
        self.assertEqual(sorted(os.listdir(self.daten)), ["archiv", "archiv.alt"])

    def test_gespeichert_wird_auch_nach_verbindungsende(self):
        # Alles kommt an, bevor entry antworten kann, dann ist die Gegenseite weg.
        self.hallo()
        self.p.send_signal(signal.SIGSTOP)
        self.speichere("a", ["1", "2"])
        self.schicke(4, "b\nx\n")
        self.schicke(4, "b\ny\n")
        self.speichere("c", ["3"])
        self.sock.close()
        self.p.send_signal(signal.SIGCONT)
        self.p.wait(5)
        self.assertEqual([self.datei(n) for n in "abc"], ["12", "x\ny\n", "3"])

    def test_beenden_und_speichern_bei_stau(self):
        os.makedirs(self.daten)
        with open(os.path.join(self.daten, "archiv"), "w") as f:
            f.write("Partie\n" * 400000)
        self.schicke(3, "archiv")
        time.sleep(0.5)     # niemand liest: entry sitzt auf 2,8 MB
        self.speichere("s", ["ja"])
        self.schicke(-1, "")
        self.p.wait(5)
        self.assertEqual(self.datei("s"), "ja")

    def test_zu_gross(self):
        os.makedirs(self.daten)
        with open(os.path.join(self.daten, "voll"), "w") as f:
            f.write("x" * (4 * 1024 * 1024))
        self.schicke(4, "voll\ny")
        self.assertEqual(self.empfange(), (102, "voll\nfehler"))
        self.assertEqual(os.path.getsize(os.path.join(self.daten, "voll")), 4 * 1024 * 1024)

    def test_ungueltige_namen(self):
        for name in ("../weg", "a/b", "A", "a.alt", "", "x" * 33, "ä"):
            self.schicke(2, f"{name}\n0\n1\ninhalt")
            self.assertEqual(self.empfange(), (102, f"{name}\nfehler"))
            self.schicke(4, f"{name}\ninhalt")
            self.assertEqual(self.empfange(), (102, f"{name}\nfehler"))
            self.schicke(3, name)
            self.assertEqual(self.empfange(), (103, f"{name}\n0\n0\n"))
        self.assertFalse(os.path.exists(os.path.join(self.daten, "..", "weg")))
        self.assertFalse(os.path.exists(self.daten))
        self.speichere("x" * 32, ["ja"])
        self.assertEqual(self.empfange(), (102, "x" * 32))

    def test_falsche_teile(self):
        self.speichere("s", ["gut"])
        self.empfange()
        self.schicke(2, "s\n0\n3\na")
        self.schicke(2, "s\n2\n3\nc")       # Teil 1 fehlt
        self.assertEqual(self.empfange(), (102, "s\nfehler"))
        for kopf in ("s\n1\n1", "s\n0\n0", "s\nx\n1"):
            self.schicke(2, kopf + "\nz")
            self.assertEqual(self.empfange(), (102, "s\nfehler"))
        self.assertEqual(self.lade("s"), "gut")

    def test_nicht_schreibbar(self):
        os.makedirs(os.path.dirname(self.daten))
        with open(self.daten, "w"):
            pass
        self.speichere("s", ["x"])
        self.assertEqual(self.empfange(), (102, "s\nfehler"))


class Sicherung(Basis):
    """Sicherung schreiben (Typ 5) und in den Dokumenten des Tablets suchen (Typ 6)"""

    def setUp(self):
        self.dokumente = tempfile.mkdtemp(prefix="entry-dokumente-")
        self.addCleanup(shutil.rmtree, self.dokumente)
        self.umgebung = {"SCHACH_XOCHITL": self.dokumente}
        super().setUp()
        self.hallo()

    def schreibe(self, tag, text, breite=8000):
        teile = [text[i:i + breite] for i in range(0, len(text), breite)] or [""]
        for i, t in enumerate(teile):
            self.schicke(5, f"{tag}\n{i}\n{len(teile)}\n{t}")
        return self.empfange()

    def suche(self, vor=0):
        self.schicke(6, str(vor))
        text, teil, von = "", 0, 1
        while teil < von:
            typ, inhalt = self.empfange()
            self.assertEqual(typ, 103)
            name, a, b, stueck = inhalt.split("\n", 3)
            self.assertEqual((name, int(a)), ("sicherung", teil))
            von, teil = int(b), teil + 1
            if von == 0:
                return None
            text += stueck
        return text

    def packe(self, zeit, json, summe=None):
        d = json.encode()
        return f"SCHACH-SICHERUNG 1 {zeit} {len(d)} {summe or format(zlib.crc32(d), '08x')}\n{json}"

    def dokument(self, kennung, name, inhalt, ordner="", geloescht="false"):
        with open(os.path.join(self.dokumente, kennung + ".metadata"), "w") as f:
            f.write('{\n    "createdTime": "1",\n    "deleted": %s,\n    "parent": "%s",\n    "type": "DocumentType",\n'
                    '    "visibleName": "%s"\n}\n' % (geloescht, ordner, name))
        if inhalt is not None:
            with open(os.path.join(self.dokumente, kennung + ".pdf"), "wb") as f:
                f.write(b"%PDF-1.4\n\xe2\x00\nstream\n" + inhalt.encode() + b"\nendstream\n%%EOF\n")

    def test_schreiben(self):
        inhalt = "%PDF-1.4\n" + "x" * 30000
        typ, pfad = self.schreibe("2026-12-13", "alt")
        self.assertEqual(typ, 105)
        typ, pfad = self.schreibe("2026-12-27", inhalt)
        ziel = os.path.join(self.daten, "export")
        self.assertEqual((typ, pfad), (105, os.path.join(ziel, "Schach-Sicherung-2026-12-27.pdf")))
        self.assertEqual(os.listdir(ziel), ["Schach-Sicherung-2026-12-27.pdf"])
        with open(pfad) as f:
            self.assertEqual(f.read(), inhalt)

    def test_schreiben_scheitert(self):
        self.assertEqual(self.schreibe("../boese", "x"), (105, "fehler"))
        self.schicke(5, "2026-12-27\n1\n2\nx")
        self.assertEqual(self.empfange(), (105, "fehler"))
        self.schicke(2, "stand\n0\n2\nx")     # Teile verschiedener Arten nie mischen
        self.schicke(5, "stand\n1\n2\nx")
        self.assertEqual(self.empfange(), (105, "fehler"))
        os.makedirs(self.daten, exist_ok=True)
        with open(os.path.join(self.daten, "export"), "w") as f:
            f.write("im Weg")
        self.assertEqual(self.schreibe("2026-12-27", "x"), (105, "fehler"))

    def test_neueste_gueltige(self):
        json = '{"stand":"%s"}' % ("y" * 20000)
        gut = self.packe(2000, json)
        self.dokument("a", "Schach-Sicherung-2026-12-01", self.packe(1000, "{}"))
        self.dokument("b", "Schach-Sicherung-2026-12-02", gut)
        self.dokument("c", "Schach-Sicherung-2026-12-03", self.packe(3000, "{}", "00000000"))
        self.dokument("d", "Schach-Sicherung-2026-12-04", self.packe(4000, "{}")[:-1] + "")
        self.dokument("e", "Schach-Sicherung-2026-12-05", self.packe(5000, "{}"), ordner="trash")
        self.dokument("f", "Schach-Sicherung-2026-12-06", self.packe(6000, "{}"), geloescht="true")
        self.dokument("g", "Mein Tagebuch", self.packe(7000, "{}"))
        self.dokument("h", "Schach-Sicherung-2026-12-08", None)
        self.dokument("i", "Schach-Sicherung-2026-12-09", "SCHACH-SICHERUNG 1 9 999999999 00000000\n")
        vorher = sorted((n, os.stat(os.path.join(self.dokumente, n)).st_mtime_ns) for n in os.listdir(self.dokumente))
        self.assertEqual(self.suche(), gut)
        self.assertEqual(self.suche(2001), gut)
        self.assertEqual(self.suche(2000), self.packe(1000, "{}"))
        self.assertIsNone(self.suche(1000))
        self.lege_ordner("x")
        self.dokument("j", "Schach-Sicherung-2026-12-10", self.packe(8000, "{}"), ordner="x")
        self.assertEqual(self.suche(), self.packe(8000, "{}"))
        self.lege_ordner("x", oben="trash")                  # mit dem Ordner gelöscht
        self.assertEqual(self.suche(), gut)
        for name in ("x.metadata", "j.metadata", "j.pdf"):
            os.remove(os.path.join(self.dokumente, name))
        nachher = sorted((n, os.stat(os.path.join(self.dokumente, n)).st_mtime_ns) for n in os.listdir(self.dokumente))
        self.assertEqual(vorher, nachher)

    def lege_ordner(self, kennung, name="reMattable", oben="", art="CollectionType", mehr=""):
        with open(os.path.join(self.dokumente, kennung + ".metadata"), "w") as f:
            f.write('{\n    "createdTime": "1",%s\n    "parent": "%s",\n    "type": "%s",\n    "visibleName": "%s"\n}\n'
                    % (mehr, oben, art, name))

    def suche_ordner(self):
        self.schicke(7, "ordner")
        typ, inhalt = self.empfange()
        name, teil, von, kennung = inhalt.split("\n", 3)
        self.assertEqual((typ, name, teil), (103, "ordner", "0"))
        return kennung if von == "1" else None

    def test_ordner(self):
        self.assertIsNone(self.suche_ordner())
        self.lege_ordner("a", oben="trash")
        self.lege_ordner("b", art="DocumentType")
        self.lege_ordner("c", name="reMattable 2")
        self.lege_ordner("d", name="Mein reMattable")
        self.lege_ordner("e", mehr='\n    "deleted": true,')
        self.assertIsNone(self.suche_ordner())
        self.lege_ordner("h", oben="i")                      # Ordner darüber im Papierkorb
        self.lege_ordner("i", name="Spiele", oben="a")
        self.lege_ordner("k", oben="l")                      # im Kreis
        self.lege_ordner("l", name="Kreis", oben="k")
        self.assertIsNone(self.suche_ordner())
        self.lege_ordner("m", oben="fehlt")                  # Ordner darüber noch nicht aus der Cloud da
        self.assertEqual(self.suche_ordner(), "m")
        self.lege_ordner("g", oben="c")                      # verschoben, gilt weiter
        self.assertEqual(self.suche_ordner(), "g")
        self.lege_ordner("f")
        self.assertEqual(self.suche_ordner(), "f")      # bei mehreren immer derselbe
        shutil.rmtree(self.dokumente)
        self.assertIsNone(self.suche_ordner())
        os.mkdir(self.dokumente)

    def test_nichts_da(self):
        self.assertIsNone(self.suche())
        os.rmdir(self.dokumente)
        self.assertIsNone(self.suche())
        os.mkdir(self.dokumente)


class Kabel(unittest.TestCase):
    """werkzeuge/sichern.sh und zurueckspielen.sh; "ssh" führt die Befehle hier in einem Ordner aus"""

    def setUp(self):
        self.ordner = tempfile.mkdtemp(prefix="kabel-")
        self.addCleanup(shutil.rmtree, self.ordner)
        self.tablet = os.path.join(self.ordner, "tablet/.local/share/schach")
        self.mac = os.path.join(self.ordner, "mac")
        self.lege(self.tablet, stand="Tablet", partien="Tablet")
        self.lege(self.mac, stand="Mac", partien="Mac" * 5000)
        self.lege(os.path.join(self.ordner, "bin"), ssh="""#!/bin/bash
while [ "$1" = -o ]; do pfad="$2"; shift 2; case "$pfad" in ControlPath=*) weg="${pfad#*=}";; esac; done
echo "$1 ${2%%$'\\n'*} $weg" >> "$HOME/ssh.log"
[ "$1" = -O ] && { [ "$2" != check ] || [ -n "${OFFEN:-}" ]; exit; }
shift
if [ -n "${ABBRUCH:-}" ]; then head -c 4096 | sh -c "$*"; else exec sh -c "$*"; fi
""")
        os.chmod(os.path.join(self.ordner, "bin", "ssh"), 0o755)

    def lege(self, ordner, **dateien):
        os.makedirs(ordner)
        for name, inhalt in dateien.items():
            with open(os.path.join(ordner, name), "w") as f:
                f.write(inhalt)

    def lies(self, *pfad):
        with open(os.path.join(*pfad)) as f:
            return f.read()

    def rufe(self, skript, ziel, **mehr):
        env = dict(os.environ, HEIM=os.path.join(self.ordner, "tablet"), HOME=self.ordner,
                   PATH=os.path.join(self.ordner, "bin") + ":" + os.environ["PATH"], **mehr)
        return subprocess.run([os.path.join(os.path.realpath(HIER), "..", "werkzeuge", skript), ziel], env=env, cwd=self.ordner,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True).returncode

    def test_zurueckspielen(self):
        self.assertEqual(self.rufe("zurueckspielen.sh", "mac"), 0)
        self.assertEqual(self.lies(self.tablet, "partien"), "Mac" * 5000)
        vorher, = [n for n in os.listdir(os.path.dirname(self.tablet)) if ".vorher-" in n]
        self.assertEqual(self.lies(os.path.dirname(self.tablet), vorher, "stand"), "Tablet")

    def test_offene_verbindung(self):
        """wird mitbenutzt, nicht beendet, und der Ordner .ssh bleibt heil"""
        self.lege(os.path.join(self.ordner, ".ssh"), config="meins")
        dauer = os.path.join(self.ordner, ".ssh/schach-tablet")
        for skript, ziel in (("zurueckspielen.sh", "mac"), ("sichern.sh", "ziel")):
            self.assertEqual(self.rufe(skript, ziel, OFFEN="1"), 0)
        self.assertEqual(self.lies(self.ordner, ".ssh/config"), "meins")
        zeilen = self.lies(self.ordner, "ssh.log").splitlines()
        self.assertTrue(all(z.endswith(" " + dauer) for z in zeilen), zeilen)
        self.assertFalse([z for z in zeilen if z.startswith("-O exit")])
        os.remove(os.path.join(self.ordner, "ssh.log"))     # ohne offene Verbindung: eigene, am Ende beendet
        self.assertEqual(self.rufe("sichern.sh", "ziel2"), 0)
        ende, = [z for z in self.lies(self.ordner, "ssh.log").splitlines() if z.startswith("-O exit")]
        self.assertFalse(ende.endswith(dauer))
        self.assertEqual(self.lies(self.ordner, ".ssh/config"), "meins")

    def test_nur_bei_geschlossener_app(self):
        entry = subprocess.Popen(["sleep", "60"])
        self.addCleanup(entry.wait)
        self.addCleanup(entry.kill)
        proc = os.path.join(self.ordner, "proc")
        self.lege(os.path.join(proc, str(entry.pid)), cmdline="backend/entry\0/tmp/schach.sock\0")
        self.lege(os.path.join(proc, "1"), cmdline="./backend/stockfish\0")
        self.assertNotEqual(self.rufe("zurueckspielen.sh", "mac", PROC=proc), 0)
        self.assertEqual(self.lies(self.tablet, "stand"), "Tablet")
        self.assertIsNone(entry.poll())
        os.remove(os.path.join(proc, "1", "cmdline"))
        self.assertEqual(self.rufe("zurueckspielen.sh", "mac", PROC=proc), 0)
        self.assertEqual(self.lies(self.tablet, "stand"), "Mac")
        self.assertEqual(entry.wait(5), -signal.SIGUSR1)

    def test_zurueckspielen_nie_halb(self):
        self.assertNotEqual(self.rufe("zurueckspielen.sh", "mac", ABBRUCH="1"), 0)
        self.assertEqual(self.lies(self.tablet, "stand"), "Tablet")
        os.chmod(os.path.join(self.mac, "partien"), 0)      # am Mac nicht lesbar
        self.assertNotEqual(self.rufe("zurueckspielen.sh", "mac"), 0)
        self.assertEqual(self.lies(self.tablet, "stand"), "Tablet")

    def test_sichern(self):
        self.assertEqual(self.rufe("sichern.sh", "ziel"), 0)
        tag, = os.listdir(os.path.join(self.ordner, "ziel"))
        self.assertEqual(self.lies(self.ordner, "ziel", tag, "partien"), "Tablet")

    def test_sichern_halb_ist_erkennbar(self):
        os.chmod(os.path.join(self.tablet, "partien"), 0)
        self.assertNotEqual(self.rufe("sichern.sh", os.path.join(self.ordner, "ziel")), 0)
        for name in os.listdir(os.path.join(self.ordner, "ziel")):
            self.assertTrue(name.endswith("-unvollstaendig"), name)


if __name__ == "__main__":
    unittest.main()
