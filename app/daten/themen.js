.pragma library

// Deutsche Namen der Lichess-Themen, in Gruppen für die Auswahl.
// Reine Merkmale (Länge, Vorteil, Meisterpartie …) fehlen mit Absicht und werden nirgends gezeigt.

var GRUPPEN = [
    { titel: "Taktik", themen: {
        fork: "Gabel", pin: "Fesselung", skewer: "Spieß", discoveredAttack: "Abzugsangriff",
        discoveredCheck: "Abzugsschach", doubleCheck: "Doppelschach", hangingPiece: "Ungedeckte Figur",
        capturingDefender: "Verteidiger schlagen", deflection: "Ablenkung", attraction: "Hinlenkung",
        clearance: "Räumung", interference: "Unterbrechung", intermezzo: "Zwischenzug", xRayAttack: "Röntgenangriff",
        sacrifice: "Opfer", quietMove: "Stiller Zug", defensiveMove: "Verteidigungszug", trappedPiece: "Gefangene Figur",
        collinearMove: "Zug auf der Wirkungslinie", zugzwang: "Zugzwang", exposedKing: "Offener König",
        kingsideAttack: "Angriff am Königsflügel", queensideAttack: "Angriff am Damenflügel", attackingF2F7: "Angriff auf f2/f7"
    } },
    { titel: "Matt", themen: {
        mate: "Matt", mateIn1: "Matt in 1", mateIn2: "Matt in 2", mateIn3: "Matt in 3", mateIn4: "Matt in 4",
        mateIn5: "Matt in 5+", backRankMate: "Grundreihenmatt", smotheredMate: "Ersticktes Matt",
        anastasiaMate: "Anastasia-Matt", arabianMate: "Arabisches Matt", balestraMate: "Balestra-Matt",
        blindSwineMate: "Zwei Türme auf der 7.", bodenMate: "Boden-Matt", cornerMate: "Eckmatt",
        doubleBishopMate: "Läuferpaar-Matt", dovetailMate: "Taubenschwanz-Matt", epauletteMate: "Epauletten-Matt",
        hookMate: "Haken-Matt", killBoxMate: "Käfig-Matt", morphysMate: "Morphy-Matt", operaMate: "Opern-Matt",
        pillsburysMate: "Pillsbury-Matt", swallowstailMate: "Schwalbenschwanz-Matt", triangleMate: "Dreiecks-Matt",
        vukovicMate: "Vuković-Matt"
    } },
    { titel: "Phasen", themen: {
        opening: "Eröffnung", middlegame: "Mittelspiel", endgame: "Endspiel", pawnEndgame: "Bauernendspiel",
        knightEndgame: "Springerendspiel", bishopEndgame: "Läuferendspiel", rookEndgame: "Turmendspiel",
        queenEndgame: "Damenendspiel", queenRookEndgame: "Dame und Turm", advancedPawn: "Weit vorgerückter Bauer",
        promotion: "Umwandlung", underPromotion: "Unterverwandlung", enPassant: "En passant", castling: "Rochade"
    } }
];

var THEMEN = GRUPPEN.reduce((alle, g) => Object.assign(alle, g.themen), {});
