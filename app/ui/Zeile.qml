import QtQuick

// Antippbare Zeile, voreingestellt über die ganze Breite: links der Name, rechts eine Nebenangabe oder ein Haken.
Rectangle {
    id: zeile
    property string text: ""
    property string rechts: ""
    property bool haken: false
    property int randLinks: 48
    property int randRechts: 48
    readonly property int breite: width - randLinks - randRechts
    readonly property color schrift: flaeche.pressed ? "white" : "black"
    signal getippt()

    width: 954
    height: 150
    color: flaeche.pressed ? "black" : "white"

    Text {
        id: name
        x: zeile.randLinks
        width: Math.min(implicitWidth, zeile.breite - (zeile.haken ? 64 : 0))
        height: parent.height
        text: zeile.text
        color: zeile.schrift
        font.pixelSize: 36
        minimumPixelSize: 28
        fontSizeMode: Text.HorizontalFit
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }

    Text {
        anchors.right: parent.right
        anchors.rightMargin: zeile.randRechts
        width: Math.min(implicitWidth, zeile.breite - name.width - 32)
        height: parent.height
        text: zeile.rechts
        color: zeile.schrift
        font.pixelSize: 28
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }

    Item {
        visible: zeile.haken
        anchors.right: parent.right
        anchors.rightMargin: zeile.randRechts
        anchors.verticalCenter: parent.verticalCenter
        width: 40
        height: 40
        Rectangle { x: -1; y: 23; width: 18; height: 6; rotation: 45; antialiasing: true; color: zeile.schrift }
        Rectangle { x: 7; y: 17; width: 36; height: 6; rotation: -50; antialiasing: true; color: zeile.schrift }
    }

    Rectangle {
        x: zeile.randLinks
        width: zeile.breite
        height: 2
        anchors.bottom: parent.bottom
        color: "black"
    }

    MouseArea { id: flaeche; anchors.fill: parent; onClicked: zeile.getippt() }
}
