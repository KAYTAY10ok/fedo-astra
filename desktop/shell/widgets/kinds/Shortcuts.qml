pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// Application launchers. Without a list of their own, they follow the dock favourites.
Tile {
    id: root

    readonly property var chosen: String(option("apps") || "").split(",").map(s => s.trim()).filter(s => s)
    readonly property var ids: chosen.length > 0 ? chosen : Prefs.get("dockFavorites")
    readonly property bool labelled: option("labels") === true && body.height >= 66
    readonly property real side: Math.min(56, body.height - (labelled ? 20 : 0))

    readonly property int capacity: Math.max(1, Math.floor((body.width + 12) / (cell + 12))) * Math.max(1, Math.floor((body.height + 12) / (side + (labelled ? 20 : 0) + 12)))
    // The widget shows whole icons only: the first ones that fit.
    readonly property var shown: ids.map(id => Apps.find(id)).filter(e => e).slice(0, capacity)

    Flow {
        id: flow

        anchors.centerIn: parent
        width: Math.min(parent.width, root.shown.length * (root.cell + spacing) - spacing)
        spacing: 12

        Repeater {
            model: root.shown

            Item {
                id: launcher

                required property var modelData

                width: root.cell
                height: root.side + (root.labelled ? 20 : 0)

                AppIcon {
                    anchors.horizontalCenter: parent.horizontalCenter
                    size: root.side
                    name: launcher.modelData.name
                    source: Apps.icon(launcher.modelData.icon)
                    scale: area.pressed ? 0.94 : 1
                    opacity: area.containsMouse ? 1 : 0.92
                }

                Txt {
                    visible: root.labelled
                    anchors.bottom: parent.bottom
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    kind: "caption"
                    color: Theme.fg
                    text: launcher.modelData.name
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Apps.launch(launcher.modelData)
                }
            }
        }
    }

    readonly property real cell: labelled ? Math.max(side, 72) : side
}
