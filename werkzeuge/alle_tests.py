"""Alle Tests, in unabhängigen Teilen gleichzeitig; das zeitempfindliche Hintergrundprogramm zuletzt allein.
Aufruf: python3 werkzeuge/alle_tests.py – Protokolle und Bilder in .werkzeuge/tests"""
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
W = Path(__file__).resolve().parent.parent
L = W / ".werkzeuge/tests"
(L / "bilder").mkdir(parents=True, exist_ok=True)
PY = str(W / ".werkzeuge/venv/bin/python")
teile = []
for d in ("oberflaeche", "ablauf", "sicherung_ui", "zu_zweit_ui", "uhr_ui", "auswertung_ui", "lernen_ui"):
    klasse, namen = None, []
    for z in (W / f"tests/{d}_test.py").read_text().splitlines():
        if m := re.match(r"class (\w+)", z): klasse = m[1]
        elif m := re.match(r"    def (test_\w+)", z): namen.append(f"{klasse}.{m[1]}")
    n = {"auswertung_ui": 3, "lernen_ui": 7}.get(d, 2)
    teile += [(d, i, namen[i::n]) for i in range(n)]
def lauf(t):
    d, i, namen = t; start = time.time()
    p = subprocess.run([PY, f"tests/{d}_test.py", *namen], cwd=W, capture_output=True, text=True, env={**os.environ, "BILDER": str(L / "bilder")})
    (L / f"{d}-{i}.log").write_text(p.stdout + p.stderr)
    gelaufen = int(re.search(r"Ran (\d+)", p.stderr)[1])
    return d, i, len(namen), gelaufen, p.returncode, time.time() - start, re.findall(r"^(?:FAIL|ERROR): (\w+)", p.stderr, re.M)
knoten = subprocess.run("node --test tests/*.test.js", shell=True, cwd=W, capture_output=True, text=True)
print(" ".join(re.findall(r"^ℹ (?:tests|pass|fail) \d+", knoten.stdout, re.M)))
summe, gut = 0, knoten.returncode == 0
with ThreadPoolExecutor(6) as pool:
    for d, i, soll, ist, code, zeit, fehler in pool.map(lauf, sorted(teile, key=lambda t: t[0] not in ("lernen_ui", "auswertung_ui"))):
        summe += ist; gut &= code == 0 and soll == ist
        print(f"{d}-{i}: {ist}/{soll} {'OK' if code == 0 else 'FEHLER ' + ' '.join(fehler)} {zeit:.0f}s")
p = subprocess.run([PY, "tests/backend_test.py"], cwd=W, capture_output=True, text=True)
(L / "backend.log").write_text(p.stderr); summe += int(re.search(r"Ran (\d+)", p.stderr)[1]); gut &= p.returncode == 0
print("backend:", p.stderr.strip().splitlines()[-1], "| Python gesamt", summe, "| alles gut:", gut)
