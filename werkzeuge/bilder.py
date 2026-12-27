"""Erzeugt Figuren, Brettmuster und Symbol als PNG. Aufruf: venv/bin/python werkzeuge/bilder.py <ordner mit SVG>

Figuren: Colin M. L. Burnett (Cburnett), Wikimedia Commons, BSD-Lizenz.
Ein weißer Saum trennt die Figuren vom Muster der dunklen Felder, wie im gedruckten Diagramm.
"""
import math
import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtSvg import QSvgRenderer

FELD = 119
SAUM = 3
ZIEL = Path(__file__).resolve().parent.parent / "app"


def leer(breite, hoehe, farbe=Qt.transparent):
    bild = QImage(breite, hoehe, QImage.Format_ARGB32_Premultiplied)
    bild.fill(farbe)
    return bild


def figur(svg, groesse, saum):
    roh = leer(groesse, groesse)
    p = QPainter(roh)
    rand = saum + 1
    QSvgRenderer(str(svg)).render(p, QRectF(rand, rand, groesse - 2 * rand, groesse - 2 * rand))
    p.end()
    weiss = QImage(roh)
    p = QPainter(weiss)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(weiss.rect(), Qt.white)
    p.end()
    fertig = leer(groesse, groesse)
    p = QPainter(fertig)
    for i in range(32):
        w = 2 * math.pi * i / 32
        p.drawImage(QPointF(saum * math.cos(w), saum * math.sin(w)), weiss)
    p.drawImage(0, 0, roh)
    p.end()
    return fertig


def dunkles_feld(groesse, abstand=8, dicke=2):
    """Schraffur, die an jeder Feldgrenze gleich beginnt."""
    bild = leer(groesse, groesse, Qt.white)
    for y in range(groesse):
        for x in range(groesse):
            if (x + y) % abstand < dicke:
                bild.setPixelColor(x, y, QColor(Qt.black))
    return bild


def main():
    app = QGuiApplication(["bilder", "-platform", "offscreen"])
    quelle = Path(sys.argv[1])
    ordner = ZIEL / "figuren"
    ordner.mkdir(parents=True, exist_ok=True)
    for art in "kqrbnp":
        for farbe, kuerzel in (("l", "w"), ("d", "b")):
            figur(quelle / f"{art}{farbe}.svg", FELD, SAUM).save(str(ordner / f"{kuerzel}{art.upper()}.png"))
    dunkles_feld(FELD).save(str(ordner / "dunkel.png"))

    symbol = leer(150, 150)
    p = QPainter(symbol)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(Qt.black, 5))
    p.setBrush(Qt.white)
    p.drawRoundedRect(QRectF(5, 5, 140, 140), 18, 18)
    p.drawImage(10, 8, figur(quelle / "nd.svg", 130, 0))
    p.end()
    symbol.save(str(ZIEL / "icon.png"))
    del app


main()
