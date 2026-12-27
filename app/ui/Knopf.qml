import QtQuick

// Knopf mit Text oder Pfeil. In einer Reihe mit Abstand 24 ergeben "anteil" Knöpfe zusammen die volle Breite.
Rectangle {
    id: knopf
    property string text: ""
    property string unter: ""       // kleine zweite Zeile
    property int pfeil: 0           // -1 zurück, 1 vor
    property bool haupt: false      // höchstens einer je Seite
    property bool gewaehlt: false   // gewählte Möglichkeit
    property int anteil: 1
    readonly property bool dunkel: haupt !== flaeche.pressed
    signal getippt()

    // Winkel aus zwei Balken um den Punkt (x, y): ‹ und › fehlen womöglich in der Geräteschrift.
    component Winkel: Item {
        id: winkel
        property int richtung: 1
        property color farbe: "black"
        Repeater {
            model: [-1, 1]
            Rectangle {
                required property int modelData
                x: -20
                y: modelData * 12 - 3
                width: 40
                height: 6
                rotation: -45 * modelData * winkel.richtung
                antialiasing: true
                color: winkel.farbe
            }
        }
    }

    width: (858 - 24 * (anteil - 1)) / anteil
    height: 104
    radius: 6
    color: dunkel ? "black" : "white"
    border.width: gewaehlt ? 10 : 3
    border.color: "black"

    Column {
        anchors.centerIn: parent
        width: parent.width - 32

        Text {
            width: parent.width
            text: knopf.text
            color: knopf.dunkel ? "white" : "black"
            font.pixelSize: 36
            minimumPixelSize: 28
            fontSizeMode: Text.HorizontalFit
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignHCenter
        }
        Text {
            visible: knopf.unter !== ""
            width: parent.width
            text: knopf.unter
            color: knopf.dunkel ? "white" : "black"
            font.pixelSize: 28
            horizontalAlignment: Text.AlignHCenter
        }
    }

    Winkel {
        visible: knopf.pfeil !== 0
        x: knopf.width / 2
        y: knopf.height / 2
        richtung: knopf.pfeil
        farbe: knopf.dunkel ? "white" : "black"
    }

    MouseArea {
        id: flaeche
        anchors.fill: parent
        onClicked: knopf.getippt()
    }
}
