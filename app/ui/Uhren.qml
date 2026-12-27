import QtQuick
import net.asivery.ApploadUtils
import "../logik/uhr.js" as Uhr

// Beide Schachuhren nebeneinander, die laufende schwarz hinterlegt.
Item {
    id: uhren
    property var zeiten: null           // {w, b, bonus}: Rest vor dem jetzigen Zug
    property var seiten: ["w", "b"]     // links, rechts
    property var namen: ["Weiß", "Schwarz"]
    property string dran: ""
    property bool laeuft: false
    property double verbraucht: 0       // im jetzigen Zug
    property double seit: 0             // so weit ist gezählt
    readonly property double rest: zeiten && dran ? zeiten[dran] - verbraucht : 0
    signal abgelaufen()

    x: 48
    y: 1160
    width: 858
    height: 72

    onLaeuftChanged: weiter()

    // Neuer Zug
    function beginne() {
        verbraucht = 0;
        weiter();
    }

    function weiter() {
        seit = Date.now();
        if (laeuft) stelle();
        else takt.stop();
    }

    function stelle() {
        takt.interval = Math.max(1, Uhr.bisSprung(rest));
        takt.restart();
    }

    function zaehle() {
        if (!laeuft) return;
        nimmZeit();
        if (rest > 0) stelle();
        else abgelaufen();
    }

    function nimmZeit() {
        const jetzt = Date.now();
        if (laeuft) verbraucht += Uhr.vergangen(seit, jetzt);
        seit = jetzt;
    }

    // Die Zeiten zum Speichern, null ohne Uhr; nach einem Zug kommt der Bonus dazu. Danach gehört beginne() dazu.
    function stand(gezogen) {
        if (!zeiten) return null;
        const neu = Object.assign({}, zeiten);
        if (laeuft) neu[dran] = Math.max(0, rest) + (gezogen ? zeiten.bonus : 0);
        return neu;
    }

    Timer { id: takt; onTriggered: uhren.zaehle() }

    DisplayMethodArea {
        anchors.fill: parent
        displayMethod: uhren.laeuft && uhren.rest <= 60000 ? DisplayMethodArea.Fast : DisplayMethodArea.Content
    }

    Repeater {
        model: 2
        Rectangle {
            id: feld
            required property int index
            readonly property string farbe: uhren.seiten[index]
            readonly property bool aktiv: uhren.laeuft && uhren.dran === farbe
            x: index * 441
            width: 417
            height: parent.height
            radius: 6
            color: aktiv ? "black" : "white"
            Text {
                x: 24
                height: parent.height
                text: uhren.namen[feld.index]
                color: feld.aktiv ? "white" : "black"
                font.pixelSize: 28
                verticalAlignment: Text.AlignVCenter
            }
            Text {
                objectName: "uhr-" + feld.farbe
                anchors.right: parent.right
                anchors.rightMargin: 24
                height: parent.height
                text: uhren.zeiten ? Uhr.text(uhren.dran === feld.farbe ? uhren.rest : uhren.zeiten[feld.farbe], feld.aktiv) : ""
                color: feld.aktiv ? "white" : "black"
                font.pixelSize: 48
                verticalAlignment: Text.AlignVCenter
            }
        }
    }
}
