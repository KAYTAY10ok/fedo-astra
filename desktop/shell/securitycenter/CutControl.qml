pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// The emergency button, its verification report, and the way back.
Column {
    id: root

    readonly property bool busy: Cli.isBusy("cut")

    spacing: 8

    Rectangle {
        visible: !Security.cut
        width: parent.width
        height: 56
        radius: Theme.radiusCard
        color: Theme.alpha(Theme.danger, area.pressed ? 0.38 : area.containsMouse ? 0.26 : 0.16)
        opacity: root.busy ? 0.7 : 1
        activeFocusOnTab: true
        border.width: activeFocus ? 2 : 1
        border.color: activeFocus ? Theme.fg : Theme.alpha(Theme.danger, 0.6)
        Accessible.role: Accessible.Button
        Accessible.name: "Couper toutes les communications"
        Keys.onReturnPressed: Security.cutAll()

        Row {
            anchors.centerIn: parent
            spacing: 12

            Spinner {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.busy
                size: 20
                color: Theme.danger
            }

            Icon {
                anchors.verticalCenter: parent.verticalCenter
                visible: !root.busy
                name: "unplug"
                size: 22
                weight: 2
                color: Theme.danger
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                size: 14
                font.weight: Font.Bold
                color: Theme.danger
                text: root.busy ? "Coupure en cours…" : "Couper toutes les communications"
            }
        }

        MouseArea {
            id: area

            anchors.fill: parent
            enabled: !root.busy
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: Security.cutAll()
        }
    }

    Txt {
        visible: !Security.cut && Security.lastCut === null
        width: parent.width
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        kind: "caption"
        text: "Coupe tous les liens réseau, le Wi-Fi et le Bluetooth, puis vérifie que plus rien ne passe."
    }

    Banner {
        visible: Security.lastCut !== null && !Security.lastCut.ok
        width: parent.width
        kind: "danger"
        text: Security.lastCut === null ? "" : Security.lastCut.error || "La vérification signale un point non conforme."
    }

    Column {
        visible: Security.lastCut !== null && Security.lastCut.checks.length > 0
        width: parent.width
        spacing: 5

        Repeater {
            model: Security.lastCut ? Security.lastCut.checks : []

            Row {
                id: check

                required property var modelData

                width: root.width
                spacing: 9

                Icon {
                    name: check.modelData.ok ? "check" : "close"
                    size: 15
                    color: check.modelData.ok ? Theme.ok : Theme.danger
                }

                Txt {
                    width: root.width - 24
                    size: 12
                    wrapMode: Text.Wrap
                    text: check.modelData.label + (check.modelData.detail ? " — " + check.modelData.detail : "")
                }
            }
        }
    }

    Btn {
        visible: Security.cut
        width: parent.width
        size: 44
        kind: "primary"
        icon: "rollback"
        text: "Rétablir les communications"
        busy: root.busy
        onClicked: Security.restoreAll()
    }

    Txt {
        visible: Security.cut
        width: parent.width
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        kind: "caption"
        text: "Une authentification administrateur est demandée. Depuis une console : noctis net restore"
    }
}
