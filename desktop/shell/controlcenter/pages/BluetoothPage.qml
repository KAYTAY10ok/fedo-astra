import QtQuick
import Quickshell
import qs.services
import qs.components
import qs.popups
import "../parts"

Page {
    title: "Bluetooth"
    detail: "Un clic connecte ou déconnecte un appareil ; un appareil à proximité est d'abord associé."

    actions: Btn {
        visible: Bt.available
        icon: "sliders"
        text: "Gestionnaire"
        onClicked: Quickshell.execDetached(["blueman-manager"])
    }

    Group {
        inset: 18

        BluetoothPanel {
            width: parent.width
            limit: 24
        }
    }
}
