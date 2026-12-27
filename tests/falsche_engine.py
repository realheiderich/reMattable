#!/usr/bin/env python3
"""Ersatz für Stockfish in backend_test.py. Befehle außerhalb von UCI lösen Sonderfälle aus."""
import os
import signal
import sys
import time


def aus(text):
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def main():
    if os.environ.get("FALSCH_PIDS"):
        with open(os.environ["FALSCH_PIDS"], "a") as f:
            f.write(f"{os.getpid()}\n")
    if os.environ.get("FALSCH_MODUS") == "stirbt":
        sys.exit(1)

    linien = 1
    haengt = False
    for zeile in sys.stdin:
        befehl = zeile.split()
        if not befehl:
            continue
        if befehl[0] == "uci":
            aus("id name Falsch")
            aus("uciok")
        elif befehl[0] == "isready":
            aus("readyok")
        elif befehl[0] == "setoption" and befehl[2] == "MultiPV":
            linien = int(befehl[4])
        elif befehl[0] == "go":
            # "go lang N": N Züge je Zugfolge
            zuege = " ".join(["e2e4"] * (int(befehl[2]) if befehl[1:2] == ["lang"] else 3))
            aus("info string score pv nur Text")
            for tiefe in (1, 2):
                for nr in range(1, linien + 1):
                    aus(f"info depth {tiefe} multipv {nr} score cp {nr} nodes 10 pv {zuege}")
            aus("info depth 3 multipv 1 score cp 99 lowerbound nodes 20 pv a2a3")
            aus("info depth 3 multipv 1 score cp -99 upperbound nodes 20 pv a2a3")
            aus("info depth 3 currmove e2e4 currmovenumber 1")
            aus("info depth 3 score cp 5 nodes 30")
            aus("bestmove e2e4 ponder e7e5")
        elif befehl[0] == "spaet":
            time.sleep(0.3)
            aus("readyok")
        elif befehl[0] == "riesig":
            aus("x" * 100000)
            aus("danach")
        elif befehl[0] == "halb":
            # Absturz mitten in der Suche und mitten in einer Zeile
            for nr in (1, 2, 3):
                aus(f"info depth 1 multipv {nr} score cp 7 nodes 1 pv a2a3")
            os.write(1, b"info depth 2 multi")
            os._exit(3)
        elif befehl[0] == "taub":
            aus("taub")
            time.sleep(60)
        elif befehl[0] == "absturz":
            os._exit(3)
        elif befehl[0] == "stur":
            haengt = True
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            aus("stur")
        elif befehl[0] == "quit" and not haengt:
            return
    while haengt:
        time.sleep(1)


main()
