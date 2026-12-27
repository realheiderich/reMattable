"""Zeigt die App am Mac und spielt dabei AppLoad nach. Das echte Hintergrundprogramm und Stockfish laufen mit.

Aufruf: .werkzeuge/venv/bin/python werkzeuge/vorschau.py [--daten ordner] [--rcc datei]
Als Modul: from vorschau import Vorschau  (siehe tests/oberflaeche_test.py)
"""
import argparse
import os
import random
import shutil
import signal
import socket
import string
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
STOCKFISH = WURZEL / ".werkzeuge/sf-mac/stockfish/stockfish-macos-universal"
BREITE, HOEHE = 954, 1696

os.environ.setdefault("QML_XHR_ALLOW_FILE_READ", "1")
os.environ.setdefault("QML_DISABLE_DISK_CACHE", "1")

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QResource, QSocketNotifier, Qt, QUrl, Signal, Slot, Property, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQml import QJSValue, QQmlEngine, QQmlExpression, qmlRegisterType
from PySide6.QtQuick import QQuickView


def baue_hintergrund(ziel):
    """Übersetzt backend/entry.c für den Mac (Datagramm-Socket statt SEQPACKET)."""
    subprocess.run(["clang", "-std=c11", "-O1", "-g", "-Wall", "-Wextra", "-DTEST_FD", "-o", str(ziel), str(WURZEL / "backend/entry.c")], check=True)
    return ziel


class AppLoad(QObject):
    """Nachbau des QML-Typs aus rm-appload: gleiche Eigenschaften, gleiches Paketformat."""

    messageReceived = Signal(int, str)
    applicationIDChanged = Signal()
    hintergrund = None  # Pfad des übersetzten Programms
    umgebung = {}
    aktiv = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._id = ""
        self._kanal = None
        self._prozess = None

    def _lese_id(self):
        return self._id

    def _setze_id(self, wert):
        self._id = wert
        self._starte()

    applicationID = Property(str, _lese_id, _setze_id, notify=applicationIDChanged)

    def _starte(self):
        hier, dort = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        for s in (hier, dort):
            for art in (socket.SO_SNDBUF, socket.SO_RCVBUF):
                s.setsockopt(socket.SOL_SOCKET, art, 1 << 20)
        self._prozess = subprocess.Popen([str(self.hintergrund), f"fd:{dort.fileno()}"], pass_fds=[dort.fileno()],
                                         env={**os.environ, **self.umgebung})
        dort.close()
        self._kanal = hier
        self._kopf = None
        self._melder = QSocketNotifier(hier.fileno(), QSocketNotifier.Read, self)
        self._melder.activated.connect(self._empfange)
        AppLoad.aktiv = self
        self._sende(-2, "1")

    def _sende(self, typ, inhalt):
        daten = inhalt.encode()
        self._kanal.send(struct.pack("=ii", typ, len(daten)))
        self._kanal.send(daten)

    def _empfange(self):
        paket = self._kanal.recv(1 << 20)
        if self._kopf is None:
            if len(paket) != 8:
                raise RuntimeError(f"Kopf mit {len(paket)} Bytes")
            self._kopf = struct.unpack("=ii", paket)
            if self._kopf[1] <= 0:
                raise RuntimeError("Hintergrundprogramm sendet eine leere Nachricht")
            return
        (typ, laenge), self._kopf = self._kopf, None
        if len(paket) != laenge or laenge >= 32768:
            raise RuntimeError(f"Nachricht {typ}: {len(paket)} statt {laenge} Bytes")
        self.messageReceived.emit(typ, paket.decode())

    @Slot(int, str)
    def sendMessage(self, typ, inhalt):
        if self._prozess:   # nach dem Schließen laufen die Uhren der Oberfläche noch kurz weiter
            self._sende(typ, inhalt)

    @Slot()
    def terminate(self):
        raise RuntimeError("terminate() bringt die Tablet-Oberfläche zum Absturz")

    def beende(self):
        if self._prozess is None:
            return
        self._melder.setEnabled(False)
        try:
            self._sende(-3, "0")
            self._sende(-1, "close")
            self._prozess.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            self._prozess.kill()
        self._kanal.close()
        self._prozess = None


class Vorschau:
    """Eine laufende App mit Hilfen zum Antippen, Warten und Fotografieren."""

    app = None

    def __init__(self, daten=None, rcc=None, sichtbar=False, engine=STOCKFISH, dokumente=None, ersatz=WURZEL / "werkzeuge/ersatz"):
        if Vorschau.app is None:
            if not sichtbar:
                os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            Vorschau.app = QGuiApplication(["schach"])
            qmlRegisterType(AppLoad, "net.asivery.AppLoad", 1, 0, "AppLoad")
        self.temp = Path(tempfile.mkdtemp(prefix="schach-"))
        self.daten = Path(daten) if daten else self.temp / "daten"
        AppLoad.hintergrund = baue_hintergrund(self.temp / "entry")
        AppLoad.umgebung = {"SCHACH_DATEN": str(self.daten), "SCHACH_ENGINE": str(engine),
                             "SCHACH_XOCHITL": str(dokumente or self.temp / "dokumente")}
        self.meldungen = []
        qInstallMessageHandler(self._meldung)

        self.fenster = QQuickView()
        self.fenster.engine().addImportPath(str(ersatz))
        self.fenster.setResizeMode(QQuickView.SizeRootObjectToView)
        self.fenster.resize(BREITE, HOEHE)
        if rcc:
            # AppLoad hängt die Ressourcen unter einem zufälligen Präfix ein.
            praefix = "/" + "".join(random.choices(string.ascii_lowercase, k=10))
            if not QResource.registerResource(str(rcc), praefix):
                raise RuntimeError("resources.rcc lässt sich nicht laden")
            self.fenster.setSource(QUrl(f"qrc:{praefix}/ui/Main.qml"))
        else:
            self.fenster.setSource(QUrl.fromLocalFile(str(WURZEL / "app/ui/Main.qml")))
        if self.fenster.status() != QQuickView.Ready:
            raise RuntimeError("\n".join(str(f.toString()) for f in self.fenster.errors()))
        self.geschlossen = False
        self.wurzel.close.connect(self._geschlossen)
        self.fenster.show()
        self.warte(0.1)

    def _meldung(self, art, ort, text):
        self.meldungen.append(text)
        print("QML:", text, file=sys.stderr)

    def _geschlossen(self):
        """Die App hat sich selbst geschlossen: Wie AppLoad die Oberfläche sofort abräumen."""
        self.geschlossen = True
        AppLoad.aktiv.beende()
        self.fenster.setSource(QUrl())

    @property
    def wurzel(self):
        return self.fenster.rootObject()

    def warte(self, sekunden):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.app.processEvents()
            time.sleep(0.005)

    def warte_bis(self, bedingung, sekunden=15, was=""):
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.app.processEvents()
            if bedingung():
                return
            time.sleep(0.005)
        raise AssertionError(f"Zeit abgelaufen: {was or bedingung}")

    def suche(self, name):
        """Sichtbares Element mit diesem objectName oder None."""
        def durch(teil):
            if not teil.isVisible():
                return None
            if teil.objectName() == name:
                return teil
            for kind in teil.childItems():
                treffer = durch(kind)
                if treffer:
                    return treffer
            return None
        return durch(self.wurzel)

    def js(self, ausdruck):
        """Wertet JavaScript im Wurzelelement aus, z. B. v.js("zustand.stand.karten.length")."""
        lauf = QQmlExpression(QQmlEngine.contextForObject(self.wurzel), self.wurzel, ausdruck)
        wert = lauf.evaluate()
        if lauf.hasError():
            raise AssertionError(lauf.error().toString())
        wert = wert[0] if isinstance(wert, tuple) else wert
        return wert.toVariant() if isinstance(wert, QJSValue) else wert

    def text(self, name):
        """Text eines sichtbaren Elements, sonst None."""
        teil = self.suche(name)
        return teil.property("text") if teil else None

    def tippe(self, ziel, y=None, doppelt=False):
        """Tippt auf einen Punkt (x, y) oder die Mitte des Elements mit diesem objectName.

        Die kurze Sperre nach einem Seitenwechsel wird dabei übersprungen, damit Tests nicht warten müssen.
        doppelt=True tippt gleich danach noch einmal auf dieselbe Stelle, egal was dort inzwischen liegt."""
        ruhe = self.wurzel.findChild(QObject, "ruhe")
        if ruhe.property("running"):
            ruhe.setProperty("running", False)
            self.warte(0.03)    # neue Seite einmal zeichnen, sonst liegen die Knöpfe noch nicht richtig
        if y is None:
            teil = self.suche(ziel)
            if teil is None:
                raise AssertionError(f"„{ziel}“ ist nicht zu sehen")
            punkt = teil.mapToScene(QPointF(teil.width() / 2, teil.height() / 2))
        else:
            punkt = QPointF(ziel, y)
        if not (0 <= punkt.x() < BREITE and 0 <= punkt.y() < HOEHE):
            raise AssertionError(f"„{ziel}“ liegt außerhalb des Bildschirms: {punkt}")
        for _ in range(2 if doppelt else 1):
            for art, knopf in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
                ereignis = QMouseEvent(art, punkt, punkt, Qt.LeftButton, knopf, Qt.NoModifier)
                self.app.sendEvent(self.fenster, ereignis)
            self.warte(0.05)

    def schachprogramm(self):
        """Prozessnummer des eigenen Schachprogramms oder None."""
        kinder = subprocess.run(["pgrep", "-P", str(AppLoad.aktiv._prozess.pid)], capture_output=True, text=True).stdout.split()
        return int(kinder[0]) if kinder else None

    def toete_schachprogramm(self):
        os.kill(self.schachprogramm(), signal.SIGKILL)

    def melde_oberflaeche(self):
        """AppLoad meldet noch einmal, dass die Oberfläche da ist."""
        AppLoad.aktiv._sende(-2, "1")

    def foto(self, datei):
        self.warte(0.1)
        self.fenster.grabWindow().save(str(datei))

    def schliesse(self):
        if AppLoad.aktiv:
            AppLoad.aktiv.beende()
        self.fenster.close()
        self.fenster.deleteLater()
        self.warte(0.05)
        qInstallMessageHandler(None)
        shutil.rmtree(self.temp, ignore_errors=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--daten", default=str(WURZEL / ".werkzeuge/vorschau-daten"))
    p.add_argument("--rcc")
    a = p.parse_args()
    v = Vorschau(daten=a.daten, rcc=a.rcc, sichtbar=True)
    schirm = v.app.primaryScreen().availableGeometry()
    faktor = min(1, schirm.height() * 0.92 / HOEHE)
    v.fenster.setResizeMode(QQuickView.SizeViewToRootObject)
    v.wurzel.setTransformOrigin(v.wurzel.TransformOrigin.TopLeft)
    v.wurzel.setScale(faktor)
    v.fenster.setTitle("reMattable – Vorschau")
    v.fenster.resize(int(BREITE * faktor), int(HOEHE * faktor))
    v.wurzel.close.connect(v.app.quit)
    v.app.exec()
    v.schliesse()


if __name__ == "__main__":
    main()
