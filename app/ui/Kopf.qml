import QtQuick

// Kopfzeile: Zurück-Pfeil, Titel, rechts eine Angabe oder die Warteanzeige.
Item {
    id: kopf
    property string titel: ""
    property string angabe: ""
    property bool wartet: false
    property bool pfeil: true
    signal zurueck()

    y: 76
    width: 954
    height: 112

    Rectangle {
        id: knopf
        objectName: "zurueck"
        visible: kopf.pfeil
        width: 112
        height: 112
        color: flaeche.pressed ? "black" : "white"

        Knopf.Winkel { x: 60; y: 56; richtung: -1; farbe: flaeche.pressed ? "white" : "black" }
        MouseArea { id: flaeche; anchors.fill: parent; onClicked: kopf.zurueck() }
    }

    Text {
        objectName: "titel"
        x: kopf.pfeil ? 120 : 48
        width: (rechts.visible ? rechts.x : warten.visible ? warten.x : 906) - x - 24
        height: parent.height
        text: kopf.titel
        color: "black"
        font.pixelSize: 48
        minimumPixelSize: 28
        fontSizeMode: Text.HorizontalFit
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }

    Text {
        id: rechts
        objectName: "angabe"
        visible: kopf.angabe !== "" && !kopf.wartet
        anchors.right: parent.right
        anchors.rightMargin: 48
        height: parent.height
        text: kopf.angabe
        color: "black"
        font.pixelSize: 28
        verticalAlignment: Text.AlignVCenter
    }

    Warten {
        id: warten
        objectName: "wartet"
        visible: kopf.wartet
        anchors.right: parent.right
        anchors.rightMargin: 48
        anchors.verticalCenter: parent.verticalCenter
    }
}
