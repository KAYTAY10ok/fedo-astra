import QtQuick
import qs.services
import qs.components

PopupSurface {
    name: "audio"
    cardWidth: 340

    Column {
        width: parent.width
        spacing: 12

        PanelTitle {
            text: "Son"
            page: "audio"
        }

        AudioPanel {
            width: parent.width
        }
    }
}
