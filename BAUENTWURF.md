# Bauentwurf: reMattable – Schach fürs reMarkable Paper Pro Move

Der Name steht nur in Titeln. Kennungen bleiben „schach“ (App-ID, Datenordner, Sicherungen), sonst wären Spielstand und Sicherungen nicht mehr zu finden.

Verbindlich für alle, die hier bauen. Abweichungen erst hier eintragen, dann bauen.

## Ziel
Schach **lernen** und ernsthaft gegen den Computer spielen, ganz ohne Internet. Kein Spielkram: keine Abzeichen,
keine Serien, keine Maskottchen, keine Animationen. Was die App über eine Stellung behauptet, muss stimmen.

## Entscheidungen
| Frage | Entscheidung | Grund |
| --- | --- | --- |
| App-Weg | AppLoad (läuft in der Tablet-Oberfläche) | kein Linux-SDK nötig, Start aus dem Menü, Schlaf regelt das Tablet |
| Oberfläche | QML + JavaScript, `resources.rcc` | direkt am Mac testbar |
| Regeln, Lernlogik, UCI | reines JavaScript | dieselben Dateien laufen in Node-Tests und auf dem Gerät |
| Hintergrundprogramm | kleines C-Programm `backend/entry` | verbindet Oberfläche, Schachprogramm und Speicher; bewusst dumm |
| Schachprogramm | Stockfish 19, offizielles Paket, eigener Prozess | glibc passt (braucht ≤ 2.35, Gerät 2.43), wählt dotprod selbst |
| Aufgaben | Auswahl aus der Lichess-Datenbank (CC0) | echte Partiestellungen mit geprüften Lösungen |

## Gerät
954 × 1696 px hochkant, 264 ppi (1 mm ≈ 10,4 px). Feld 119 px (11,5 mm), Brett 952 px, je 1 px Rand.
Knöpfe mindestens 94 px hoch. Obere 75 px: dort blendet AppLoad beim Wischen seine Leiste ein, also nichts Wichtiges.

## Ordner
```
app/manifest.json  icon.png  application.qrc
app/ui/*.qml       Oberfläche
app/logik/*.js     Logik (QML-Bibliothek UND Node)
app/daten/         Lektionen, Aufgaben, Eröffnungen
app/figuren/*.png  Figuren, Brettmuster
backend/entry.c
werkzeuge/         Bauen, Aufspielen, Daten erzeugen, Vorschau am Mac
tests/             Node- und Python-Tests
```

## Regeln für JavaScript in app/logik und app/daten
- Erste Zeile `.pragma library`. Danach nur Funktionen und `var` auf oberster Ebene, kein import/export/require.
- Braucht eine Datei eine andere, steht direkt nach `.pragma library` die Zeile `.import "regeln.js" as Regeln`.
- Sprachumfang ES2016: let/const, Pfeilfunktionen, Template-Strings sind erlaubt. NICHT: `?.`, `??`, Objekt-Spread, async/await,
  BigInt, benannte Regex-Gruppen, `**`, Klassenfelder, `Array.prototype.at/flat/flatMap`, `Object.fromEntries`, `replaceAll`.
- Kein Zugriff auf Uhr oder Zufall im Inneren: Zeit (`jetzt`, Millisekunden) und Zufall (`zufall`, Funktion → [0,1)) werden übergeben.
- Tests laden die Dateien über `tests/lade.js` (`lade("regeln")` → Objekt mit allen Funktionen), das `.pragma`/`.import` auflöst.

## Datenformen
- **Feld**: Zahl 0–63, a1 = 0, b1 = 1, …, h8 = 63.
- **Figur**: Zeichen wie in FEN (`"P"`…`"k"`), leer = `""`.
- **Stellung**: `{brett: [64], amZug: "w"|"b", rochade: "KQkq"|Teilmenge|"-", ep: -1|Feld, halb: Zahl, zug: Zahl}`. Wird nie verändert; Ziehen liefert eine neue.
- **Zug**: `{von, nach, figur, schlag: ""|Figur, umw: ""|"q"|"r"|"b"|"n", art: ""|"doppel"|"ep"|"kurz"|"lang"}`. Als Text: UCI (`e2e4`, `e7e8q`, Rochade `e1g1`).
- **Partie**: `{startFen, zuege: [uci], ...}`. Stellungen werden daraus nachgespielt.
- **Bewertung**: `{cp: Zahl|null, matt: Zahl|null}` immer aus **Sicht von Weiß** (matt > 0: Weiß setzt matt; matt = 0 kommt nur bei Mattstellungen vor und trägt zusätzlich `sieger`).

## app/logik/regeln.js
`START`, `ausFen(fen)` → Stellung oder null (auch bei unmöglichen Stellungen: Königszahl, Gegner im Schach, Bauern auf 1/8, falsche Rochaderechte werden bereinigt),
`zuFen(s)`, `legaleZuege(s)`, `zuegeVon(s, feld)`, `ziehe(s, zug)`, `uci(zug)`, `ausUci(s, text)` → Zug|null, `imSchach(s)`, `koenigsfeld(s, farbe)`,
`angegriffen(s, feld, vonFarbe)`, `schluessel(s)` (en passant nur, wenn das Schlagen wirklich legal ist), `perft(s, tiefe)`,
`spieleNach(startFen, zuege)` → `{stellungen: [...], fehler: -1|Index}`,
`lage(stellungen)` → `{ende: ""|"matt"|"patt"|"tot"|"fuenffach"|"75zuege", sieger: ""|"w"|"b", schach: bool, antrag: ""|"dreifach"|"50zuege"}`,
`feldName(n)`, `feldZahl("e4")`, `kannMattsetzen(s, farbe)`.
FIDE 2023: Matt, Patt, tote Stellung (mindestens: K–K, K+L–K, K+S–K, nur Läufer gleicher Feldfarbe), fünffache Wiederholung und 75 Züge beenden sofort (Matt geht vor);
dreifache Wiederholung und 50 Züge nur auf Antrag.

## app/logik/notation.js
`san(s, zug, sprache)` (`"de"`: K D T L S, `"en"`: K Q R B N; Schach `+`, Matt `#`, Rochade `O-O`), `ausSan(s, text)` (en), `linie(s, uciListe, sprache)` → Text mit Zugnummern,
`pgn({startFen, zuege, weiss, schwarz, ergebnis, datum})` (en, sieben Pflichtangaben, 80 Zeichen Umbruch, bei eigener Startstellung `SetUp`/`FEN`).

## app/logik/bewertung.js
Eigene Umsetzung der von Lichess veröffentlichten Formeln (kein fremder Code):
`c(cp)=2/(1+exp(-0.00368208*cp))-1`; `gewinn(bew)` = 50+50·c(cp auf ±1000, Matt = ±1000).
`urteil(vorher, nachher, farbe)` → `""|"ungenau"|"fehler"|"patzer"`: Verlust an c (cp ungekappt, Sicht des Ziehenden) ≥ 0,1 / 0,2 / 0,3.
Matt neu gegen sich: vorher cp < −999 ungenau, < −700 Fehler, sonst Patzer. Eigenes Matt verloren: danach cp > 999 ungenau, > 700 Fehler, sonst Patzer.
`zugGenauigkeit(winVorher, winNachher)` = 100 wenn nicht gesunken, sonst `103.1668100711649*exp(-0.04354415386753951*diff)-3.166924740191411+1`, begrenzt 0–100.
`partieGenauigkeit(bewertungen, farbe)`: Mittel aus gewichtetem und harmonischem Mittel; Fenster `clamp(floor((n-1)/10),2,8)`, erstes Fenster (Größe−2)-mal vorangestellt,
Gewicht = Standardabweichung (durch n) begrenzt 0,5–12, im harmonischen Mittel max(1, Wert). Der gespielte beste Zug bekommt nie ein Urteil.

## app/logik/maschine.js – spricht UCI über das Hintergrundprogramm
`neu(sende)` → Objekt; `sende(text)` schickt UCI-Zeilen. Methoden: `empfange(text)`, `neuGestartet()`,
`bewerte({startFen, zuege, knoten, linien}, fertig)` → `fertig({linien: [{bew, zuege: [uci]}], bester})`,
`spiele({startFen, zuege, stufe, zufall}, fertig)` → `fertig(uci)`, `abbrechen()`.
Eine Suche zurzeit, Aufträge in Reihe; abgebrochene Aufträge liefern nie ein Ergebnis. Immer die ganze Partie senden (`position … moves …`), damit Wiederholung
und 50 Züge gelten. Bewertungen in Sicht von Weiß umrechnen. Nach einem Neustart des Schachprogramms Einstellungen und laufenden Auftrag wiederholen (höchstens zweimal, dann `fertig(null)`).
Am Anfang und nach jedem Neustart `stop`, `ucinewgame`, `isready`: nur so kommt ein altes `bestmove` vor `readyok`. `bewerte` stellt den besten Zug immer voran.
Einstellungen: Threads 1 beim Spielen, 2 beim Bewerten; Hash 16. Stockfish 19 beendet sich bei illegalen Zügen: nie ungeprüft senden.

### Spielstufen (`staerke.js`)
12 Stufen, ohne erfundene Elo-Zahl unterhalb von 1320.
- 1–5 (Anfänger): volle Suche mit kleiner Knotenzahl und MultiPV über alle Züge, dann Auswahl mit Fehlern. Je Stufe: Obergrenze des Verlusts, Fehlerquote, Streuung.
  Fehler sollen menschlich wirken (übersehene Drohung, ungenauer Zug), nicht zufällig. Einzügiges Matt wird je Stufe mit steigender Wahrscheinlichkeit gesehen.
- 6–11: `UCI_LimitStrength` mit `UCI_Elo` 1320, 1500, 1700, 1900, 2200, 2600, `go depth 10 movetime 1000`. Anzeige „Engine-Elo“. Laut Quelltext wählt Stockfish den schwächeren Zug spätestens bei Tiefe 8; mehr Rechnen ändert nichts.
- 12: volle Stärke, `go movetime 2000`.
`waehle(linien, stufe, zufall, stellung)` ist rein und getestet. Testpartien (`werkzeuge/stufen_turnier.js`, je 40–80): jede Stufe holt 64–84 % gegen die darunter.

## app/logik/lernen.js
- **Aufgabenwertung**: `{wert, zahl}`, Start 800 (oder gewählt), Elo-Formel gegen die Aufgabenwertung, K = 60 (erste 20), 32 (bis 100), dann 16. Nur der erste Versuch zählt.
- **Wiederholung**: Karte `{id, stufe, faellig, …}`; Abstände 1, 3, 7, 16, 35, 90 Tage; falsch → zurück auf 1 Tag, richtig auf der letzten Stufe → gelernt.
  `faellige(karten, jetzt)`, `beantwortet(karte, richtig, jetzt)`. Tage zählen nach lokalem Kalendertag.
- **Themen**: je Thema `{richtig, falsch}` gleitend über die letzten 20; `schwaechen(themen)` → Themen mit mindestens 8 Versuchen und schlechtester Quote.
- **Auswahl**: `naechste(liste, wertung, gesehen, zufall)` → Aufgabe im Bereich ±100 um die Wertung, nicht zuletzt gesehen.

## Aufgaben
Dateien `app/daten/aufgaben/<band>.txt` (band = Wertung auf 100 abgerundet), Zeile `id;fen;zuege;wertung;themen` (Züge/Themen mit Leerzeichen).
Der **erste Zug ist der des Gegners**: ausführen, dann beginnt die Aufgabe. Falsch ist jeder andere Zug, **außer er setzt matt** – dann ist die Aufgabe an jeder Stelle gelöst.
Laden per `XMLHttpRequest` über relativen Pfad.

## Lektionen
`app/daten/lektionen.js`: `var LEKTIONEN = [{id, stufe: 1–4, titel, schritte: […]}]`. Texte: eigene, deutsch, höchstens 220 Zeichen je Schritt, Du-Form, ohne Floskeln.
Schrittarten:
- `{art:"zeigen", text, fen, zuege?: [uci], pfeile?: ["e2e4"], felder?: ["f7"]}` – `zuege` werden mit „Weiter“ einzeln gezeigt.
- `{art:"zug", text, fen, linie: [[uci,…], uci, [uci,…], …], matt?: true, hinweis}` – abwechselnd erlaubte Züge des Lernenden und Antwort des Gegners. `matt: true`: jedes Matt gilt.
- `{art:"aufgaben", text, thema, von, bis, anzahl}` – aus der Aufgabensammlung.
- `{art:"ausspielen", text, fen, seite: "w"|"b", ziel: "matt"|"umwandlung"|"remis", zuege: Zahl}` – gegen die volle Engine.
Jede Stellung wird mit den eigenen Regeln **und** Stockfish geprüft: Lösungen sind wirklich die besten Züge, gleich gute stehen mit in der Liste, „Matt in n“ stimmt genau.

## Hintergrundprogramm (backend/entry.c)
Start durch AppLoad: `argv[1]` = Socketpfad, Arbeitsordner = App-Ordner. Client: `AF_UNIX`/`SOCK_SEQPACKET`, connect bis zu 100-mal im Abstand von 20 ms.
Nachricht = zwei Pakete: Kopf `int32 typ, int32 laenge`, dann `laenge` Bytes UTF-8. Beim Empfang **immer** das zweite Paket lesen (auch bei Länge 0).
Beim Senden **nie** Länge 0, immer < 32 KB, `MSG_NOSIGNAL`.

| Typ | Richtung | Inhalt |
| --- | --- | --- |
| −1 | AppLoad → | beenden: Engine beenden, 500 ms warten, Ende |
| −2 | AppLoad → | Oberfläche da (kann mehrfach kommen): 100 senden, Engine starten falls nötig |
| −3 | AppLoad → | Oberfläche weg; bei Inhalt „0“ Engine beenden, selbst weiterlaufen |
| 1 | Oberfläche → | UCI-Zeilen, unverändert an die Engine |
| 2 | Oberfläche → | speichern: `name\nteil\nvon\ninhalt` (teil ab 0) |
| 3 | Oberfläche → | laden: `name` |
| 4 | Oberfläche → | anhängen: `name\ninhalt` (Partiearchiv) |
| 5 | Oberfläche → | Sicherung als PDF: `tag\nteil\nvon\ninhalt`, Antwort 105 |
| 6 | Oberfläche → | neueste Sicherung suchen, bei Inhalt > 0 die neueste vor dieser Zeit (ms); Antwort 103 mit Namen `sicherung` |
| 7 | Oberfläche → | Ordner „reMattable“ suchen; Antwort 103 mit Namen `ordner` und der Kennung |
| 100 | → Oberfläche | `bereit` |
| 101 | → Oberfläche | Engine-Zeilen. `info`-Zeilen werden gesammelt (je MultiPV-Nummer nur die letzte mit `score` und `pv`, ohne `lowerbound`/`upperbound`) und erst mit `bestmove` gemeinsam gesendet, `bestmove` zuletzt |
| 102 | → Oberfläche | gespeichert: `name` oder `name\nfehler` |
| 103 | → Oberfläche | geladen: `name\nteil\nvon\ninhalt`; nicht vorhanden: `name\n0\n0\n`; da, aber unlesbar: `name\n0\n0\nfehler` |
| 104 | → Oberfläche | Engine: `neu` (wieder gestartet) oder `aus` (startet nicht) |
| 105 | → Oberfläche | Pfad der geschriebenen Sicherung oder `fehler` |

Namen nur `[a-z0-9-]{1,32}`. Ablage `$SCHACH_DATEN` oder `/home/root/.local/share/schach/`. Speichern: Zwischendatei, `fsync`, umbenennen; vorige Fassung als `.alt` behalten,
beim Laden darauf zurückfallen. Teile ≤ 8000 Zeichen, UTF-8 nicht mitten im Zeichen trennen. Engine: `./backend/stockfish`, `fork/exec`, `PR_SET_PDEATHSIG`; stirbt sie, neu starten, höchstens 3-mal in 60 s.
Liest die Engine 256 KB lang nicht mehr, gilt sie als abgestürzt. Anhängen meldet `fehler`, wenn das Archiv da, aber unlesbar ist; eine leere Datei zählt beim Laden wie eine fehlende.
Nichts darf blockieren (poll, Puffer). Zum Testen am Mac: `-DTEST_FD` verwendet statt des Pfads einen übergebenen Datagramm-Socket (`fd:N`).

## Oberfläche
Vorbild ist ein gutes gedrucktes Schachbuch: Diagramm, Notation, viel Weiß. Deutsch, so wenig Text wie möglich; nichts erklären, was man sieht oder beim Antippen merkt.
Reines Schwarz und Weiß (kein Grau, keine Farbe), keine Schatten, keine Animation, keine Popups von Qt, keine Wischlisten (Blättern mit Knöpfen). Je Zug ändern sich nur die betroffenen Felder.
Einzige Bewegung: `Warten.qml`, drei Quadrate, alle 700 ms wandert das gefüllte weiter. Immer statt „lädt/rechnet“-Texten.

### Maße (px, Fläche 954 × 1696)
| Bereich | y | Inhalt |
| --- | --- | --- |
| Sperrzone | 0–75 | leer (AppLoad-Leiste) |
| Kopf | 76–188 | Zurück-Pfeil links (112 × 112; auf der Startseite schließt er die App), Titel, rechts höchstens eine Angabe |
| Brett | 196–1148 | auf jeder Seite an derselben Stelle, 952 breit, x = 1 |
| Text | 1172–1536 | höchstens 6 Zeilen |
| Knöpfe | 1560–1664 | höchstens 3 nebeneinander, 104 hoch |

Seitenrand 48. Schriftgrade 48 (Titel), 36 (Knöpfe, Text), 28 (Nebenangaben); nichts kleiner als 28 außer Koordinaten (22). Standardschrift des Geräts, Breite nie fest annehmen (`fontSizeMode`/`elide`).
Knopf: Rand 3, Ecken 6, Text schwarz auf weiß; Hauptknopf weiß auf schwarz; beim Drücken umgekehrt. Höchstens ein Hauptknopf je Seite.

### Brett (`Brett.qml`)
Eigenschaften `brett` (64er-Feld), `unten` ("w"/"b"), `auswahl` (Feld/−1), `ziele` (Felder), `letzter` (uci), `schach` (Feld/−1), `pfeile`, `felder`, `gesperrt`; Signal `zug(uci)` nach Prüfung durch den Aufrufer über `zuegeVon`.
Zeichen: Auswahl = Rahmen 6 px innen; Ziel = Punkt 30 px, bei Schlagzug Ring; letzter Zug = Eckwinkel an beiden Feldern; Schach = Doppelrahmen; Pfeile = schwarz mit weißem Saum.
Koordinaten in den Randfeldern. Umwandlung: Leiste mit vier Figuren (je 119) über dem Brett an der Umwandlungslinie, Tippen daneben bricht ab. Tippen auf eigene andere Figur wechselt die Auswahl.
Das Brettmuster ist EIN ruhendes Bild je Feld; Figuren sind `Image` in Originalgröße 119 (nicht skalieren). `DisplayMethodArea` um das Brett: `Content`, während Auswahl/Zielpunkte `Fast`.

### Seiten
- **Start**: Titel „reMattable“, darunter Zeilen (je 150 hoch, ganze Breite antippbar): *Weiterspielen* (je laufender Partie eine, rechts „Stufe 6 · Zug 14“ oder „Zu zweit · Zug 4“), *Lernen* (rechts nächste Lektion), *Aufgaben* (rechts „5 fällig“, sonst „Wertung 812“), *Spielen*, *Partien*, *Spielstand* (rechts „Gesichert 27.12.2026“).
- **Lektionen**: Stufe 1–4 als Reiter, Liste der Lektionen, erledigte mit Haken. Alles frei zugänglich.
- **Lektion**: Brett, Text, *Weiter*. Bei falschem Zug: Figur zurück, Hinweis. Nach zwei Fehlern *Lösung*. Fortschritt als „3/8“ im Kopf.
- **Aufgaben**: Wertung groß, darüber das Wort „Wertung“; Zeilen *Üben*, *Wiederholen* (Zahl), *Schwächen* (Thema), *Thema wählen*. Beim ersten Öffnen: Anfangswertung wählen (Neu = 600, Kann die Regeln = 800, Vereinsspieler = 1400).
- **Aufgabe**: erst Zug des Gegners zeigen, dann „Weiß am Zug“/„Schwarz am Zug“ (Brett aus Sicht des Lösers). Richtig → Antwort des Gegners → … → gelöst: Themen, Wertungsänderung, *Weiter*. Falsch → Figur zurück, „Falsch“, weiter probieren oder *Lösung*; der erste Fehlversuch zählt und legt eine Wiederholungskarte an.
- **Neue Partie**: Stufe 1–12 als Raster (1–5 „Anfänger“, 6–11 mit „Engine-Elo“, 12 „Voll“), Farbe Weiß/Schwarz/Zufall, *Bedenkzeit*, *Rücknahme erlaubt* aus/an, *Start*. Letzte Wahl vorbelegt; nach dem Ende einer Partie deren Stufe.
- **Partie**: Kopf „Stufe 6“, `Warten` rechts, solange die Engine rechnet; unter dem Brett die letzten Züge in deutscher Notation. Knöpfe: *Aufgeben* (mit Rückfrage), *Remis* (nur bei Anspruch), *Zug zurück* (nur wenn erlaubt). Ende: Ergebnis mit Grund, *Auswerten*, *Neue Partie*.
- **Auswertung**: rechnet jede Stellung (volle Stärke, 150.000 Knoten, 3 Linien), Balken statt Text, unterbrechbar und fortsetzbar. Dann: Eröffnungsname, Genauigkeit beider Seiten, Fehlerliste; mit ‹ › durch die Partie, zu jedem Fehler Pfeil des besten Zugs und seine Linie. *Fehler üben*: eigene Fehler und Patzer werden Wiederholungskarten.
- **Partien**: Liste (Datum, Stufe, Ergebnis, Züge), Tippen öffnet die Auswertung.
- **Spielstand**: *Jetzt sichern*, *Zurückholen*, *Lernstand zurücksetzen* (mit Rückfrage: Wertung, Lektionen, Karten, Themen auf null; Partien, Spielwahl und Sicherungsdatum bleiben).

### Zustand und Speicher
`Zustand.qml` (ein Objekt in Main) hält alles und speichert über das Hintergrundprogramm: `stand` (Einstellungen, Wertung, Karten, Themen, Lektionen, zuletzt gesehene Aufgaben – höchstens 500), `partie` (laufende Partie gegen den Computer), `zuzweit` (laufende Partie zu zweit), `partien` (eine JSON-Zeile je Partie, angehängt), `pgn` (dieselben Partien, angehängt), `auswertung-<nr>`.
JSON mit `fassung: 1`; unbekannte oder kaputte Inhalte dürfen die App nie am Start hindern (dann Voreinstellung, die alte Datei bleibt als `.alt`).
Eigene Fehler als Karte: `{id: "p<nr>-<halbzug>", fen, gut: [uci], …}`; `gut` = Züge, die höchstens 5 Prozentpunkte Gewinnchance schlechter sind als der beste.

### Zu zweit an einem Gerät
Eine Partie mit `stufe: 0`, `farbe: "w"` und wahlweise `drehen: true` (Brett dreht sich nach jedem Zug zum Spieler am Zug; Voreinstellung aus, weil E-Ink dabei ganz neu zeichnet). Das Schachprogramm bleibt außen vor.
- **Nebeneinander**: Je eine Partie gegen den Computer und zu zweit können offen sein; die Startseite zeigt für jede eine Zeile *Weiterspielen*. Nur eine neue Partie derselben Art beendet die offene.
- **Neue Partie**: Knopf *Zu zweit* neben Stufe 12; statt der Farbe dann „Brett drehen“ aus/an.
- **Partie**: Kopf „Zu zweit“, rechts „Weiß am Zug“. *Zug zurück* nimmt einen Halbzug zurück. Statt *Aufgeben* steht *Beenden*, danach *Weiterspielen*, *Remis* (Grund `vereinbart`), *Weiß gibt auf* (wer am Zug ist).
- **Ergebnis**: „Weiß gewinnt“, „Schwarz gewinnt“, „Remis“. PGN-Namen „Weiß“ und „Schwarz“.
- **Auswertung**: Spalten Weiß und Schwarz, Fehler und Übungskarten beider Seiten.

### Schachuhr
`app/logik/uhr.js` (Rechnen, Anzeige) und `app/ui/Uhren.qml` (beide Uhren unter dem Brett, die laufende schwarz). In der Partie `uhr: {w, b, bonus}` in ms oder `null`; `w`/`b` = Rest vor dem jetzigen Zug.
- **Wahl**: *Bedenkzeit (Minuten)* Ohne/5/10/15/30/60, dann statt der Rücknahme *Bonus je Zug (Sekunden)* 0/5/10/30. Mit Uhr gibt es keine Rücknahme.
- **Lauf**: Der erste Zug beider Seiten ist frei. Seite verlassen, Schlaf (Lücke über 15 s) und ein Ausfall des Schachprogramms halten die Uhr an. Beim Schließen der App verfällt nur die Zeit seit dem letzten Zug.
- **Anzeige**: über einer Minute alle zehn Sekunden, darunter jede Sekunde; stehende Uhren genau.
- **Ende**: Grund `zeit`; wer abläuft, verliert, außer der andere kann nicht mehr mattsetzen (`kannMattsetzen`) – dann Remis.
- **Computer**: rechnet höchstens ein Zwanzigstel seiner Restzeit und kann ebenfalls ablaufen.

## Sicherung in die reMarkable-Cloud
Die Cloud gleicht nur Dokumente ab. Darum verpackt die App den Stand in ein PDF und gibt es dem Import der Tablet-Oberfläche. Nie selbst in den xochitl-Ordner schreiben, nie rmapi.
- **Inhalt** (`app/logik/sicherung.js`): eine Seite mit Datum, dazu `stand`, `partie`, `zuzweit`, `partien`, `pgn` als Anhang, unkomprimiert und reines ASCII:
  `SCHACH-SICHERUNG 1 <Zeit in ms> <Bytes> <CRC-32>` + Zeilenumbruch + JSON. Auswertungen fehlen, die lassen sich neu rechnen.
- **Schreiben**: Typ 5 → `$SCHACH_DATEN/export/Schach-Sicherung-<Tag>.pdf` (nur die letzte bleibt dort), Antwort 105 mit vollem Pfad oder `fehler`.
- **Ordner**: „reMattable“, ganz oben in den Dokumenten. Typ 7 sucht ihn nach Namen (egal wohin er verschoben wurde, aber nicht im Papierkorb, auch nicht über einen Ordner darüber), sonst legt `LibraryController.createCollection("", name)` ihn an. Von selbst nur beim ersten Start (`stand.ordner`), danach erst wieder mit einer Sicherung. Geht das nicht, landet die Sicherung ganz oben.
- **Einführen**: `import xofm.libs.library` → `DocumentImporter.importFromUrls([url], Kennung des Ordners)`, Signale `imported(document, parent, url)` und `failed`; nur über `Qt.createQmlObject` in try/catch, damit die App ohne dieses Modul startet. Nach 30 s ohne Antwort gilt sie als gescheitert.
- **Suchen**: Typ 6 liest `*.metadata` in `$SCHACH_XOCHITL` (sonst `/home/root/.local/share/remarkable/xochitl`): Name beginnt mit „Schach-Sicherung“, nicht gelöscht, nicht im Papierkorb. Die neueste gültige kommt als 103 mit dem Namen `sicherung`.
- **Wann**: Knopf unter „Spielstand“. Von selbst beim Öffnen erst, wenn es einmal von Hand geklappt hat, dann alle 14 Tage (jede legt ein neues Dokument an).
- **Zurückholen**: nur auf Wunsch und mit Rückfrage; zuerst die neueste, *Ältere* zeigt die davor. Zuerst `stand` ohne Sicherungszeit, dann die übrigen Dateien, die Zeit zuletzt.
- Auf dem Move mit 3.29.1 erprobt: Anlegen des Ordners und Import hinein. Das Zurückholen noch nicht. Unabhängig davon geht die Sicherung per Kabel (`werkzeuge/sichern.sh`).

## Fallen
- `endpoint.terminate()` in `unloading()` bringt die Tablet-Oberfläche zum Absturz – nie aufrufen.
- Stirbt `entry` durch ein Signal, räumt AppLoad aus zwei Fäden zugleich ab und die Oberfläche stürzt ab; geschieht das beim Beenden von `xochitl`, startet das ganze Tablet neu (beides am Gerät passiert). Darum überhören `entry` und Stockfish SIGTERM und enden mit der Verbindung. Die Kabel-Skripte beenden `entry` mit SIGUSR1 (Rückgabe 0) und brechen bei offener App ab.
- Ressourcen liegen unter zufälligem Präfix: nur relative Pfade.
- Nachrichten vor Typ 100 gehen verloren.
- AppLoad 0.6.0 passt zu Geräte-Software 3.28/3.29, nicht zu 3.30.
