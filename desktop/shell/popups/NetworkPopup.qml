import QtQuick

PopupSurface {
    name: "network"
    cardWidth: 350

    Column {
        width: parent.width
        spacing: 12

        PanelTitle {
            text: "Réseau"
            page: "network"
        }

        NetworkPanel {
            width: parent.width
        }
    }
}
