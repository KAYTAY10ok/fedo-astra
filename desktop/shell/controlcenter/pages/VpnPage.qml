import QtQuick
import Quickshell
import qs.services
import qs.components
import qs.securitycenter
import "../parts"

Page {
    title: "VPN"
    detail: "Noctis ne fournit aucun VPN : importez le fichier de configuration remis par votre fournisseur ou votre entreprise."

    actions: [
        Btn {
            icon: "sliders"
            text: "Connexions avancées"
            onClicked: Quickshell.execDetached(["nm-connection-editor"])
        },
        Btn {
            icon: "download"
            text: "Importer"
            busy: Cli.isBusy("vpn-import")
            onClicked: picker.pick("Importer un VPN", ["conf", "ovpn"], path => Security.importVpn(path, null))
        }
    ]

    Group {
        inset: 10

        VpnPanel {
            width: parent.width
        }
    }

    Txt {
        width: parent.width
        wrapMode: Text.Wrap
        kind: "caption"
        lineHeight: 1.15
        text: "Fichiers acceptés : WireGuard (.conf) et OpenVPN (.ovpn). Les clés qu'ils contiennent sont confiées à NetworkManager et ne quittent pas cette machine."
    }

    FilePicker {
        id: picker
    }
}
