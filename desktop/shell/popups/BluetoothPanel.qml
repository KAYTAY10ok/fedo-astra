pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

Column {
    id: root

    property int limit: 8
    readonly property var known: Bt.devices.filter(d => d.paired)
    readonly property var nearby: Bt.devices.filter(d => !d.paired && d.name !== d.address.replace(/:/g, "-")).slice(0, limit)

    spacing: 10

    Txt {
        visible: !Bt.available
        width: parent.width
        wrapMode: Text.Wrap
        kind: "dim"
        text: "Aucun adaptateur Bluetooth détecté."
    }

    Item {
        visible: Bt.available
        width: parent.width
        height: 24

        Txt {
            anchors.verticalCenter: parent.verticalCenter
            text: Bt.blocked ? "Bloqué par rfkill" : Bt.enabled ? "Activé" : "Désactivé"
            kind: "dim"
        }

        Toggle {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            label: "Bluetooth"
            checked: Bt.enabled
            enabled: !Bt.blocked
            onToggled: on => Bt.setEnabled(on)
        }
    }

    component DeviceRow: ListRow {
        id: row

        required property var modelData

        width: root.width
        selected: modelData.connected
        icon: Bt.deviceIcon(modelData)
        title: modelData.name
        detail: modelData.connected ? "Connecté" + (modelData.batteryAvailable ? " · batterie " + Units.percent(modelData.battery) : "") : modelData.pairing ? "Association…" : modelData.paired ? "Associé" : "Disponible"
        onClicked: Bt.toggle(modelData)

        IconButton {
            anchors.verticalCenter: parent.verticalCenter
            visible: row.modelData.paired
            size: 26
            icon: "trash"
            tip: "Oublier cet appareil"
            onClicked: row.modelData.forget()
        }
    }

    Column {
        width: parent.width
        visible: Bt.enabled && root.known.length > 0
        spacing: 2

        Txt {
            kind: "label"
            text: "Mes appareils"
            bottomPadding: 4
        }

        Repeater {
            model: root.known

            DeviceRow {}
        }
    }

    Column {
        width: parent.width
        visible: Bt.enabled
        spacing: 2

        Item {
            width: parent.width
            height: 28

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                kind: "label"
                text: "À proximité"
            }

            Btn {
                anchors.right: parent.right
                size: 26
                kind: "ghost"
                text: Bt.enabled && Bt.adapter.discovering ? "Arrêter" : "Rechercher"
                onClicked: Bt.scan(!Bt.adapter.discovering)
            }
        }

        Repeater {
            model: root.nearby

            DeviceRow {}
        }

        Txt {
            visible: root.nearby.length === 0
            kind: "caption"
            text: Bt.enabled && Bt.adapter.discovering ? "Recherche en cours…" : "Aucun nouvel appareil."
        }
    }

    Component.onDestruction: Bt.scan(false)
}
