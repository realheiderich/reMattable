import QtQuick
import net.asivery.ApploadUtils

// Drei Quadrate; das gefüllte wandert alle 700 ms weiter.
Item {
    id: warten
    property int stelle: 0
    width: 96
    height: 24

    DisplayMethodArea { anchors.fill: parent; displayMethod: DisplayMethodArea.Fast }

    Repeater {
        model: 3
        Rectangle {
            required property int index
            x: index * 36
            width: 24
            height: 24
            color: index === warten.stelle ? "black" : "white"
            border.width: 3
            border.color: "black"
        }
    }

    Timer {
        interval: 700
        repeat: true
        running: warten.visible
        onTriggered: warten.stelle = (warten.stelle + 1) % 3
    }
}
