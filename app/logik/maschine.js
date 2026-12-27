.pragma library
.import "regeln.js" as Regeln
.import "staerke.js" as Staerke

// Spricht UCI mit dem Schachprogramm. Eine Suche zurzeit, Aufträge in Reihe.
// "go" wird erst beim nächsten Auftrag wieder geschickt, wenn das "bestmove" der vorigen Suche da ist;
// so kann ein verspätetes nie beim falschen Auftrag landen.
// Stellungen ohne nötige Suche werden sofort beantwortet ("fertig" kann also noch im Aufruf kommen).

var NEUVERSUCHE = 2;

function neu(sende) {
    let reihe = [];
    let aktiv = null;       // laufender Auftrag
    let gesetzt = {};       // zuletzt gesendete Einstellungen
    let abgeglichen = false; // am Anfang und nach einem Neustart kann noch eine fremde Suche laufen

    function starte() {
        aktiv.linien = [];
        aktiv.sucht = abgeglichen;
        if (!abgeglichen) {
            // "isready" allein wartet nicht auf das "bestmove" der alten Suche, "ucinewgame" schon.
            sende("stop\nucinewgame\nisready\n");
            return;
        }
        let text = "";
        for (const name in aktiv.optionen) {
            if (gesetzt[name] === aktiv.optionen[name]) continue;
            gesetzt[name] = aktiv.optionen[name];
            text += "setoption name " + name + " value " + aktiv.optionen[name] + "\n";
        }
        sende(text + aktiv.position + "\n" + aktiv.go + "\n");
    }

    function weiter() {
        while (!aktiv && reihe.length) {
            const a = reihe.shift();
            if (a.sofort !== undefined) {
                a.fertig(a.sofort);
                continue;
            }
            aktiv = a;
            starte();
        }
    }

    // Prüft die Partie mit den eigenen Regeln: das Schachprogramm bricht bei illegalen Zügen ab.
    function auftrag(partie, fertig) {
        const a = { fertig: fertig, versuche: 0, abgebrochen: false };
        const nach = Regeln.spieleNach(partie.startFen, partie.zuege);
        if (nach.fehler >= 0) {
            a.sofort = null;
            return a;
        }
        a.stellung = nach.stellungen[nach.stellungen.length - 1];
        a.lage = Regeln.lage(nach.stellungen);
        a.position = "position fen " + Regeln.zuFen(nach.stellungen[0])
            + (partie.zuege.length ? " moves " + partie.zuege.join(" ") : "");
        return a;
    }

    function einreihen(a) {
        reihe.push(a);
        weiter();
    }

    function optionen(threads, linien, elo) {
        const o = { Threads: threads, Hash: 16, MultiPV: linien, UCI_LimitStrength: !!elo };
        if (elo) o.UCI_Elo = elo;
        return o;
    }

    function bewerte(wunsch, fertig) {
        const a = auftrag(wunsch, fertig);
        if (a.sofort === undefined && a.lage.ende) {
            const bew = a.lage.ende === "matt" ? { cp: null, matt: 0, sieger: a.lage.sieger } : { cp: 0, matt: null };
            a.sofort = { linien: [{ bew: bew, zuege: [] }], bester: "" };
        }
        a.optionen = optionen(2, wunsch.linien || 1, 0);
        a.go = "go nodes " + (wunsch.knoten || 200000);
        a.ergebnis = bester => a.linien.length ? { linien: a.linien, bester: bester } : null;
        einreihen(a);
    }

    // "rest": Restzeit des Computers in ms, wenn eine Uhr läuft; er nimmt sich höchstens ein Zwanzigstel davon.
    function spiele(wunsch, fertig) {
        const a = auftrag(wunsch, fertig);
        const stufe = Staerke.STUFEN[wunsch.stufe - 1];
        if (!stufe || (a.sofort === undefined && a.lage.ende)) a.sofort = null;
        if (a.sofort === undefined) {
            const auswaehlen = !!stufe.knoten;
            a.optionen = optionen(1, auswaehlen ? 256 : 1, stufe.elo);
            const hoechstens = wunsch.rest === undefined ? Infinity : Math.max(50, Math.floor(wunsch.rest / 20));
            const zeit = Math.min(stufe.zeit || 2000, hoechstens);
            a.go = auswaehlen ? "go nodes " + stufe.knoten + (zeit < 2000 ? " movetime " + zeit : "")
                : "go " + (stufe.tiefe ? "depth " + stufe.tiefe + " " : "") + "movetime " + zeit;
            a.ergebnis = bester => auswaehlen
                ? Staerke.waehle(a.linien, wunsch.stufe, wunsch.zufall, a.stellung) || bester
                : bester;
        }
        einreihen(a);
    }

    function liesInfo(worte) {
        const s = worte.indexOf("score"), pv = worte.indexOf("pv");
        if (s < 0 || pv < 0 || worte.indexOf("lowerbound") >= 0 || worte.indexOf("upperbound") >= 0) return;
        const zuege = worte.slice(pv + 1);
        if (!Regeln.ausUci(aktiv.stellung, zuege[0])) return;
        const art = worte[s + 1];
        const wert = (aktiv.stellung.amZug === "w" ? 1 : -1) * Number(worte[s + 2]) || 0; // nie -0
        const m = worte.indexOf("multipv");
        aktiv.linien[m < 0 ? 0 : Number(worte[m + 1]) - 1] = {
            bew: art === "mate" ? { cp: null, matt: wert } : { cp: wert, matt: null },
            zuege: zuege
        };
    }

    function liesBestmove(zug) {
        const a = aktiv;
        const kein = zug === "(none)";
        if (!a.abgebrochen && !kein && !Regeln.ausUci(a.stellung, zug)) return; // gehört nicht zu dieser Stellung
        aktiv = null;
        if (!a.abgebrochen) {
            // Lücken und doppelte erste Züge entfernen
            const gesehen = {};
            a.linien = a.linien.filter(l => l && !gesehen[l.zuege[0]] && (gesehen[l.zuege[0]] = true));
            if (!kein) stelleVoran(a.linien, zug);
            a.fertig(kein ? null : a.ergebnis(zug));
        }
        weiter();
    }

    // Endet die Suche, während ein Zug gerade besser wird als der bisher beste, ist seine Bewertung nur eine
    // Untergrenze: die Zeile fehlt, und vorn steht noch der alte. Der neue ist mindestens so gut wie dieser.
    function stelleVoran(linien, zug) {
        if (!linien.length || linien[0].zuege[0] === zug) return;
        const i = linien.findIndex(l => l.zuege[0] === zug);
        linien.unshift({ bew: linien[0].bew, zuege: i < 0 ? [zug] : linien.splice(i, 1)[0].zuege });
    }

    function empfange(text) {
        const zeilen = text.split("\n");
        for (let i = 0; i < zeilen.length; i++) {
            const worte = zeilen[i].trim().split(/\s+/);
            if (worte[0] === "readyok" && !abgeglichen) {
                abgeglichen = true;
                if (aktiv) starte();
            } else if (!aktiv || !aktiv.sucht) {
                continue;
            } else if (worte[0] === "info") {
                liesInfo(worte);
            } else if (worte[0] === "bestmove") {
                liesBestmove(worte[1]);
            }
        }
    }

    function neuGestartet() {
        gesetzt = {};
        abgeglichen = false; // was zwischen Absturz und dieser Meldung gesendet wurde, rechnet das neue schon
        if (aktiv) {
            const a = aktiv;
            if (a.abgebrochen) {
                aktiv = null;
            } else if (++a.versuche > NEUVERSUCHE) {
                aktiv = null;
                a.fertig(null);
            } else {
                starte();
            }
        }
        weiter();
    }

    function abbrechen() {
        reihe = [];
        if (!aktiv || aktiv.abgebrochen) return;
        if (!aktiv.sucht) {
            aktiv = null;
            return;
        }
        aktiv.abgebrochen = true;
        sende("stop\n");
    }

    return { empfange: empfange, neuGestartet: neuGestartet, bewerte: bewerte, spiele: spiele, abbrechen: abbrechen };
}
