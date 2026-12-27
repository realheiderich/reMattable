import QtQuick

// Platzhalter für die Vorschau am Mac; auf dem Tablet wählt das Original den E-Ink-Modus.
Item {
    enum Method { UFast, Fast, Animate, Content, UI }
    property int displayMethod: DisplayMethodArea.UI
}
