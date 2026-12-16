import QtQuick
import qs.services
import qs.components

PopupSurface {
    name: "media"
    cardWidth: 440

    Column {
        width: parent.width
        spacing: 16

        Player {
            width: parent.width
            height: Math.max(implicitHeight, 112)
        }

        Spectrum {
            width: parent.width
            height: 54
            visible: Audio.playing && !Cava.missing
        }
    }
}
