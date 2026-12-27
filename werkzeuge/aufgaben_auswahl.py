#!/usr/bin/env python3
"""Wählt aus der Lichess-Aufgabendatenbank (CC0) eine Sammlung für die App.

Aufruf: curl -fsSL https://database.lichess.org/lichess_db_puzzle.csv.zst | zstd -dc | python3 -I aufgaben_auswahl.py <zielordner>

Die Auswahl ist wiederholbar: Statt Zufall entscheidet eine Prüfsumme der Aufgaben-Kennung.
"""
import csv
import heapq
import os
import sys
import zlib

BAND_MIN, BAND_MAX = 400, 2600
JE_THEMA = 40   # je Wertungsband und Motiv
JE_BAND = 500   # zusätzlich quer durch alle Themen

MOTIVE = set("""
advancedPawn anastasiaMate arabianMate attackingF2F7 attraction backRankMate bishopEndgame bodenMate capturingDefender
castling clearance defensiveMove deflection discoveredAttack discoveredCheck doubleBishopMate doubleCheck dovetailMate
enPassant endgame epauletteMate exposedKing fork hangingPiece hookMate interference intermezzo kingsideAttack knightEndgame
mateIn1 mateIn2 mateIn3 mateIn4 middlegame opening pawnEndgame pin promotion queenEndgame queenRookEndgame queensideAttack
quietMove rookEndgame sacrifice skewer smotheredMate trappedPiece underPromotion xRayAttack zugzwang
""".split())
SELTEN = {"castling", "enPassant", "underPromotion", "doubleBishopMate", "bodenMate", "anastasiaMate", "arabianMate",
          "smotheredMate", "dovetailMate", "epauletteMate", "hookMate", "interference", "xRayAttack", "zugzwang", "intermezzo"}


def gut_genug(wertung, abweichung, beliebt, gespielt, selten):
    if wertung < 1000 or selten:
        return beliebt >= 80 and gespielt >= 100 and abweichung <= 100
    return beliebt >= 90 and gespielt >= 1000 and abweichung <= 80


def merke(haufen, grenze, rang, zeile):
    """Behält je Haufen die Aufgaben mit den kleinsten Prüfsummen."""
    if len(haufen) < grenze:
        heapq.heappush(haufen, (-rang, zeile))
    elif -haufen[0][0] > rang:
        heapq.heapreplace(haufen, (-rang, zeile))


def main():
    ziel = sys.argv[1]
    os.makedirs(ziel, exist_ok=True)
    haufen, gelesen, passend = {}, 0, 0
    for z in csv.DictReader(sys.stdin):
        gelesen += 1
        wertung, themen = int(z["Rating"]), z["Themes"].split()
        motive = [t for t in themen if t in MOTIVE]
        if not motive or not gut_genug(wertung, int(z["RatingDeviation"]), int(z["Popularity"]), int(z["NbPlays"]),
                                       any(t in SELTEN for t in motive)):
            continue
        passend += 1
        band = min(max(wertung // 100 * 100, BAND_MIN), BAND_MAX)
        rang = zlib.crc32(z["PuzzleId"].encode())
        zeile = ";".join((z["PuzzleId"], z["FEN"], z["Moves"], str(wertung), " ".join(themen)))
        merke(haufen.setdefault((band, ""), []), JE_BAND, rang, zeile)
        for t in motive:
            merke(haufen.setdefault((band, t), []), JE_THEMA, rang, zeile)

    gesamt = 0
    for band in range(BAND_MIN, BAND_MAX + 1, 100):
        auswahl = {eintrag for (b, _), h in haufen.items() if b == band for eintrag in h}
        zeilen = [z for _, z in sorted(auswahl, reverse=True)]
        gesamt += len(zeilen)
        with open(os.path.join(ziel, f"{band}.txt"), "w", encoding="ascii", newline="\n") as f:
            f.write("\n".join(zeilen) + "\n")
        print(f"{band}: {len(zeilen)}")
    print(f"gelesen {gelesen}, passend {passend}, ausgewählt {gesamt}")


main()
