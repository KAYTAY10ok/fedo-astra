import QtQuick
import qs.services
import qs.components

PopupSurface {
    name: "bluetooth"
    cardWidth: 340

    Column {
        width: parent.width
        spacing: 12

        PanelTitle {
            text: "Bluetooth"
            page: "bluetooth"
        }

        BluetoothPanel {
            width: parent.width
        }
    }
}
