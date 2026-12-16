pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components

// Default web browser among the installed ones.
Column {
    id: root

    property string current: ""
    property string error: ""
    readonly property var browsers: Apps.all.filter(a => a.categories.includes("WebBrowser"))

    function refresh(): void {
        Cli.exec(["xdg-settings", "get", "default-web-browser"], result => current = result.text.trim().replace(/\.desktop$/, ""), null);
    }

    function choose(id: string): void {
        Cli.exec(["xdg-settings", "set", "default-web-browser", id + ".desktop"], result => {
            error = result.ok ? "" : result.error || "xdg-settings a échoué";
            refresh();
        }, { key: "browser" });
    }

    spacing: 2
    Component.onCompleted: refresh()

    Repeater {
        model: root.browsers

        Item {
            id: row

            required property var modelData
            readonly property bool chosen: modelData.id === root.current

            width: root.width
            height: 50

            MouseArea {
                id: area

                anchors.fill: parent
                enabled: !row.chosen && !Cli.isBusy("browser")
                hoverEnabled: true
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: root.choose(row.modelData.id)
            }

            Rectangle {
                anchors.fill: parent
                radius: Theme.radius
                color: row.chosen ? Theme.cardActive : area.containsMouse ? Theme.cardHover : "transparent"
            }

            AppIcon {
                id: logo

                x: 12
                anchors.verticalCenter: parent.verticalCenter
                size: 30
                name: row.modelData.name
                source: Apps.icon(row.modelData.icon)
            }

            Txt {
                anchors.left: logo.right
                anchors.leftMargin: 14
                anchors.right: mark.left
                anchors.verticalCenter: parent.verticalCenter
                font.weight: row.chosen ? Font.DemiBold : Font.Normal
                text: row.modelData.name
            }

            Icon {
                id: mark

                anchors.right: parent.right
                anchors.rightMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                visible: row.chosen
                name: "check"
                size: 17
            }
        }
    }

    Txt {
        visible: root.browsers.length === 0
        width: parent.width
        wrapMode: Text.Wrap
        leftPadding: 12
        topPadding: 10
        bottomPadding: 10
        kind: "dim"
        text: "Aucun navigateur installé."
    }

    Txt {
        visible: root.error !== ""
        width: parent.width
        wrapMode: Text.Wrap
        leftPadding: 12
        bottomPadding: 8
        kind: "caption"
        color: Theme.danger
        text: root.error
    }
}
