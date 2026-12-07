import QtQuick
import "../theme"

// Tło zakładek (poza pulpitem): spokojne przejście w kolor motywu i faktura,
// żeby karty nie wisiały na jednolitej czerni czy bieli.
Item {
    id: root

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Theme.bg0 }
            GradientStop { position: 1.0; color: Colors.pageTint }
        }
    }

    Image {
        anchors.fill: parent
        fillMode: Image.Tile
        horizontalAlignment: Image.AlignLeft
        verticalAlignment: Image.AlignTop
        source: Qt.resolvedUrl(Colors.lightMode ? "../../assets/images/texture-on-light.png"
                                                : "../../assets/images/texture-on-dark.png")
        opacity: Colors.lightMode ? 0.16 : 0.09
    }
}
