import QtQuick
import net.asivery.ApploadUtils
import "../logik/regeln.js" as Regeln

// Schachbrett. Mit "stellung" regelt es Auswahl, Zielpunkte und Umwandlung selbst;
// "zug" meldet nur legale Züge. Wer nur zeigen will, setzt "gesperrt".
Item {
    id: teil
    property var stellung: null
    property var brett: stellung ? stellung.brett : []
    property string unten: "w"
    property string letzter: ""     // UCI
    property int schach: stellung && Regeln.imSchach(stellung) ? Regeln.koenigsfeld(stellung, stellung.amZug) : -1
    property var pfeile: []         // ["e2e4"]
    property var felder: []         // ["f7"]
    property bool gesperrt: false
    property int auswahl: -1
    property var ziele: []
    signal zug(string uci)

    property var zuege: []          // legale Züge der gewählten Figur
    property int umwandlung: -1     // Zielfeld, solange die Figur gewählt wird

    // Doppeltippen: das zweite Tippen hebt die Auswahl nicht auf und wählt keine Umwandlungsfigur.
    Timer { id: eben; interval: 300 }

    x: 1
    y: 196
    width: 952
    height: 952

    onStellungChanged: hebeAuf()
    onGesperrtChanged: hebeAuf()

    function xVon(feld) { return (unten === "w" ? feld % 8 : 7 - feld % 8) * 119; }
    function yVon(feld) { return (unten === "w" ? 7 - (feld >> 3) : feld >> 3) * 119; }

    function hebeAuf() {
        if (auswahl < 0) return;
        auswahl = -1;
        umwandlung = -1;
        ziele = [];
        zuege = [];
    }

    function tippe(feld) {
        if (gesperrt || !stellung || (feld === auswahl && eben.running)) return;
        eben.restart();
        if (umwandlung >= 0) {
            hebeAuf();
        } else if (ziele.indexOf(feld) >= 0) {
            const passend = zuege.filter(z => z.nach === feld);
            if (passend.length > 1) umwandlung = feld;
            else melde(passend[0]);
        } else if (feld !== auswahl && Regeln.FARBE[stellung.brett[feld]] === stellung.amZug) {
            zuege = Regeln.zuegeVon(stellung, feld);
            ziele = zuege.map(z => z.nach).filter((f, i, alle) => alle.indexOf(f) === i);
            auswahl = feld;
        } else {
            hebeAuf();
        }
    }

    function melde(gewaehlt) {
        const text = Regeln.uci(gewaehlt);
        hebeAuf();
        zug(text);
    }

    // Rahmen auf einem Feld, weiß abgesetzt, damit er auf der Schraffur steht
    component Rahmen: Rectangle {
        property int feld: -1
        property bool doppelt: false
        visible: feld >= 0
        x: feld >= 0 ? teil.xVon(feld) : 0
        y: feld >= 0 ? teil.yVon(feld) : 0
        width: 119
        height: 119
        color: "transparent"
        border.width: doppelt ? 14 : 8
        border.color: "white"
        Rectangle {
            anchors.fill: parent
            color: "transparent"
            border.width: parent.doppelt ? 4 : 6
            border.color: "black"
        }
        Rectangle {
            visible: parent.doppelt
            anchors.fill: parent
            anchors.margins: 8
            color: "transparent"
            border.width: 4
            border.color: "black"
        }
    }

    component Ring: Rectangle {
        property int feld: 0
        x: teil.xVon(feld) + 2
        y: teil.yVon(feld) + 2
        width: 115
        height: 115
        radius: 57.5
        color: "transparent"
        border.width: 9
        border.color: "white"
        antialiasing: true
        Rectangle {
            anchors.fill: parent
            anchors.margins: 2
            radius: width / 2
            color: "transparent"
            border.width: 5
            border.color: "black"
            antialiasing: true
        }
    }

    DisplayMethodArea {
        anchors.fill: parent
        displayMethod: teil.auswahl >= 0 ? DisplayMethodArea.Fast : DisplayMethodArea.Content
    }

    Rectangle { anchors.fill: parent; color: "white" }

    // Dunkle Felder; beim Drehen bleibt das Muster gleich.
    Repeater {
        model: 32
        Image {
            required property int index
            x: (index % 4 * 2 + 1 - (index >> 2) % 2) * 119
            y: (index >> 2) * 119
            source: "../figuren/dunkel.png"
        }
    }

    Rectangle {
        x: -1
        y: -1
        width: 954
        height: 954
        color: "transparent"
        border.width: 2
        border.color: "black"
    }

    // Letzter Zug: Winkel in den vier Ecken beider Felder
    Repeater {
        model: 2
        Item {
            id: markiert
            required property int index
            readonly property int feld: Regeln.feldZahl(teil.letzter.slice(index * 2, index * 2 + 2))
            visible: feld >= 0
            x: feld >= 0 ? teil.xVon(feld) : 0
            y: feld >= 0 ? teil.yVon(feld) : 0
            // Erst alle Balken mit weißem Saum, dann schwarz darüber
            Repeater {
                model: 16
                Rectangle {
                    required property int index
                    readonly property int saum: index < 8 ? 2 : 0
                    readonly property bool quer: index % 2 === 0
                    readonly property int lang: (quer ? 32 : 6) + saum
                    readonly property int hoch: (quer ? 6 : 32) + saum
                    x: index & 2 ? 119 - lang : 0
                    y: index & 4 ? 119 - hoch : 0
                    width: lang
                    height: hoch
                    color: saum ? "white" : "black"
                }
            }
        }
    }

    Rahmen { feld: teil.schach; doppelt: true }
    Rahmen { feld: teil.auswahl }

    Repeater {
        model: 64
        Item {
            required property int index
            readonly property string figur: teil.brett[index] || ""
            objectName: "feld-" + Regeln.feldName(index)
            x: teil.xVon(index)
            y: teil.yVon(index)
            width: 119
            height: 119
            Image {
                visible: parent.figur !== ""
                source: parent.figur === "" ? "" : "../figuren/" + Regeln.FARBE[parent.figur] + parent.figur.toUpperCase() + ".png"
            }
        }
    }

    // Reihen am linken Rand, Linien am unteren; links unten bleibt neben jeder Figur Platz.
    Repeater {
        model: 16
        Rectangle {
            required property int index
            readonly property bool linie: index > 7
            readonly property int nr: index % 8
            readonly property int feld: teil.unten === "w" ? (linie ? nr : 56 - nr * 8) : (linie ? 63 - nr : nr * 8 + 7)
            visible: feld !== teil.schach   // sonst liegt der Doppelrahmen darunter
            x: linie ? nr * 119 + 6 : 6
            y: linie ? 952 - 6 - height : nr * 119 + 6
            width: koordinate.implicitWidth + 1
            height: 20
            color: "white"
            Text {
                id: koordinate
                anchors.verticalCenter: parent.verticalCenter
                text: Regeln.feldName(parent.feld)[parent.linie ? 0 : 1]
                color: "black"
                font.pixelSize: 22
            }
        }
    }

    Repeater {
        model: teil.felder
        Ring { required property string modelData; feld: Regeln.feldZahl(modelData) }
    }

    Repeater {
        model: teil.ziele
        Item {
            id: ziel
            required property int modelData
            readonly property bool besetzt: (teil.brett[modelData] || "") !== ""
            Ring { visible: ziel.besetzt; feld: ziel.modelData }
            Rectangle {
                visible: !ziel.besetzt
                x: teil.xVon(ziel.modelData) + 41
                y: teil.yVon(ziel.modelData) + 41
                width: 37
                height: 37
                radius: 18.5
                color: "black"
                border.width: 4
                border.color: "white"
                antialiasing: true
            }
        }
    }

    // Pfeile beginnen neben der Figur und berühren eine Figur auf dem Zielfeld nur: beide bleiben zu erkennen.
    Loader {
        active: teil.pfeile.length > 0
        sourceComponent: Canvas {
            width: 952
            height: 952
            readonly property var plan: [teil.pfeile, teil.unten, teil.brett]
            onPlanChanged: requestPaint()
            onPaint: {
                const c = getContext("2d");
                c.clearRect(0, 0, 952, 952);
                c.lineJoin = "round";
                c.strokeStyle = "white";
                c.fillStyle = "black";
                c.lineWidth = 10;
                teil.pfeile.forEach(p => {
                    const von = Regeln.feldZahl(p.slice(0, 2)), nach = Regeln.feldZahl(p.slice(2, 4));
                    if (von < 0 || nach < 0 || von === nach) return;
                    const dx = teil.xVon(nach) - teil.xVon(von), dy = teil.yVon(nach) - teil.yVon(von);
                    const lang = Math.sqrt(dx * dx + dy * dy);
                    const start = 47 * lang / Math.max(Math.abs(dx), Math.abs(dy)) + 8;
                    const spitze = lang - (teil.brett[nach] ? 30 : 0);
                    const hals = Math.max(start, spitze - 42);
                    c.save();
                    c.translate(teil.xVon(von) + 59.5, teil.yVon(von) + 59.5);
                    c.rotate(Math.atan2(dy, dx));
                    c.beginPath();
                    c.moveTo(start, -8);
                    c.lineTo(hals, -8);
                    c.lineTo(hals, -26);
                    c.lineTo(spitze, 0);
                    c.lineTo(hals, 26);
                    c.lineTo(hals, 8);
                    c.lineTo(start, 8);
                    c.closePath();
                    c.stroke();
                    c.fill();
                    c.restore();
                });
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        onPressed: maus => {
            const spalte = Math.min(7, Math.floor(maus.x / 119)), reihe = Math.min(7, Math.floor(maus.y / 119));
            teil.tippe(teil.unten === "w" ? (7 - reihe) * 8 + spalte : reihe * 8 + 7 - spalte);
        }
    }

    // Umwandlung: vier Figuren vom Zielfeld zur Brettmitte
    Repeater {
        model: teil.umwandlung >= 0 ? ["q", "r", "b", "n"] : []
        Rectangle {
            id: wahl
            required property string modelData
            required property int index
            objectName: "umwandlung-" + modelData
            x: teil.xVon(teil.umwandlung)
            y: teil.yVon(teil.umwandlung) === 0 ? index * 119 : 833 - index * 119
            width: 119
            height: 119
            color: "white"
            border.width: 4
            border.color: "black"
            Image { source: "../figuren/" + teil.stellung.amZug + wahl.modelData.toUpperCase() + ".png" }
            MouseArea {
                anchors.fill: parent
                onClicked: {
                    if (!eben.running)
                        teil.melde(teil.zuege.filter(z => z.nach === teil.umwandlung && z.umw === wahl.modelData)[0]);
                }
            }
        }
    }
}
