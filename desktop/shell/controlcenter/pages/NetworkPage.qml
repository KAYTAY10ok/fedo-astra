import QtQuick
import Quickshell
import qs.services
import qs.components
import qs.popups
import "../parts"

Page {
    title: "Réseau"
    detail: Net.online ? "Connecté : " + Net.label + "." : "Aucune connexion active."

    actions: Btn {
        visible: Net.available
        icon: "sliders"
        text: "Connexions avancées"
        onClicked: Quickshell.execDetached(["nm-connection-editor"])
    }

    Group {
        visible: Net.available

        SwitchRow {
            icon: "offline"
            title: "Mode hors ligne"
            detail: "NetworkManager ferme toutes ses connexions. Pour une coupure vérifiée, utilisez la page Sécurité."
            checked: !Net.networkingEnabled
            enabled: !Cli.isBusy("networking") && !Security.cut
            onSwitched: on => Net.setNetworking(!on)
        }
    }

    Group {
        inset: 18

        NetworkPanel {
            width: parent.width
            limit: 30
        }
    }
}
