pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

Column {
    id: root

    spacing: 4
    Component.onCompleted: Security.loadVpns()

    Txt {
        visible: Security.vpnError !== ""
        width: parent.width
        wrapMode: Text.Wrap
        kind: "caption"
        color: Theme.danger
        text: Security.vpnError
    }

    Txt {
        visible: Security.vpns.length === 0 && Security.vpnError === ""
        width: parent.width
        wrapMode: Text.Wrap
        kind: "dim"
        text: "Aucun VPN enregistré. Importez un fichier WireGuard ou OpenVPN depuis les réglages."
    }

    Repeater {
        model: Security.vpns

        ListRow {
            id: row

            required property var modelData
            readonly property bool busy: Cli.isBusy("vpn-" + modelData.name)

            width: root.width
            clickable: false
            icon: "key"
            title: modelData.name
            detail: (modelData.type ? modelData.type + " · " : "") + (modelData.active ? "connecté" : "déconnecté")

            Spinner {
                anchors.verticalCenter: parent.verticalCenter
                visible: row.busy
                size: 15
            }

            Toggle {
                anchors.verticalCenter: parent.verticalCenter
                label: "VPN " + row.modelData.name
                checked: row.modelData.active
                enabled: !row.busy && !Security.cut
                onToggled: on => Security.setVpn(row.modelData.name, on)
            }
        }
    }

    ListRow {
        width: root.width
        clickable: false
        icon: "unplug"
        title: "Coupure si le VPN tombe"
        detail: "Bloque tout trafic hors du tunnel"

        Toggle {
            anchors.verticalCenter: parent.verticalCenter
            label: "Coupure si le VPN tombe"
            checked: Security.vpn.killswitch === true
            enabled: !Cli.isBusy("killswitch")
            onToggled: on => Security.setKillswitch(on)
        }
    }
}
