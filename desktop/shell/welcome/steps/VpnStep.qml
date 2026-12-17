import QtQuick
import qs.services
import qs.components
import qs.securitycenter
import "../../controlcenter/parts"

Step {
    actions: Btn {
        icon: "download"
        text: "Importer un fichier"
        busy: Cli.isBusy("vpn-import")
        onClicked: picker.pick("Importer un VPN", ["conf", "ovpn"], path => Security.importVpn(path, null))
    }

    Group {
        note: "Fichiers acceptés : WireGuard (.conf) et OpenVPN (.ovpn). Les clés sont confiées à NetworkManager et ne quittent pas cette machine."
        inset: 14

        VpnPanel {
            width: parent.width
        }
    }

    FilePicker {
        id: picker
    }
}
