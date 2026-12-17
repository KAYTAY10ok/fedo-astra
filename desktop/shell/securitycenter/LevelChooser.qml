pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// The three security profiles with what each of them does.
Column {
    id: root

    readonly property var icons: ({ "daily": "shield", "secure-network": "shield-check", "lockdown": "shield-lock" })

    spacing: 6
    Component.onCompleted: Security.loadLevels()

    Repeater {
        model: Security.levels

        Rectangle {
            id: level

            required property var modelData
            readonly property bool current: Security.known && modelData.id === Security.level

            width: root.width
            height: text.implicitHeight + 22
            radius: Theme.radius
            color: current ? Theme.cardActive : Theme.card
            border.width: 1
            border.color: level.activeFocus ? Theme.fgDim : level.current ? Theme.lineStrong : Theme.line
            activeFocusOnTab: true
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.name
            Accessible.checked: current
            Accessible.onPressAction: level.choose()
            Keys.onReturnPressed: level.choose()
            Keys.onSpacePressed: level.choose()

            function choose(): void {
                if (area.enabled)
                    Security.setLevel(level.modelData.id);
            }

            MouseArea {
                id: area

                anchors.fill: parent
                // A degraded level can be applied again to reload its rules.
                enabled: (!level.current || Security.degraded.length > 0) && !Cli.isBusy("security")
                hoverEnabled: true
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: level.choose()
            }

            HoverFill {
                area: area
            }

            Icon {
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 22
                name: root.icons[level.modelData.id] || "shield"
                color: level.current ? Theme.fg : Theme.fgDim
            }

            Column {
                id: text

                x: 46
                width: parent.width - 86
                anchors.verticalCenter: parent.verticalCenter
                spacing: 3

                Txt {
                    width: parent.width
                    font.weight: Font.DemiBold
                    text: level.modelData.name
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    kind: "caption"
                    wrapMode: Text.Wrap
                    text: level.modelData.description
                }
            }

            Icon {
                anchors.right: parent.right
                anchors.rightMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                visible: level.current
                name: Security.degraded.length > 0 ? "warning" : "check"
                size: 17
                color: Security.degraded.length > 0 ? Theme.danger : Theme.fg
            }
        }
    }
}
