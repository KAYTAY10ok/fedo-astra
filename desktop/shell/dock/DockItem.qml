pragma ComponentBehavior: Bound
import QtQuick
import qs.services

DockTile {
    id: root

    required property var modelData
    readonly property string title: modelData.entry ? modelData.entry.name : modelData.title || modelData.id
    readonly property bool running: modelData.windows.length > 0
    readonly property bool focused: modelData.windows.some(w => w.activated)

    glyph: modelData.glyph || ""
    source: modelData.entry ? Apps.icon(modelData.entry.icon) : modelData.glyph ? "" : Apps.themedIcon(modelData.id)
    label: title
    buttons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
    onTapped: button => {
        if (button === Qt.RightButton)
            root.dock.menuFor = { item: root.modelData, at: root.mapToItem(null, root.width / 2, root.height / 2) };
        else if (button === Qt.MiddleButton && root.modelData.entry)
            Apps.launch(root.modelData.entry);
        else
            root.dock.activate(root.modelData);
    }

    Grid {
        id: dots

        visible: root.running
        columns: root.dock.vertical ? 1 : 3
        spacing: 3
        x: root.dock.side === "left" ? -width - 1 : root.dock.side === "right" ? parent.width + 1 : (parent.width - width) / 2
        y: root.dock.vertical ? (parent.height - height) / 2 : parent.height + 1

        Repeater {
            model: Math.min(3, root.modelData.windows.length)

            Rectangle {
                readonly property real length: root.focused && root.modelData.windows.length === 1 ? 12 : 4

                width: root.dock.vertical ? 4 : length
                height: root.dock.vertical ? length : 4
                radius: 2
                color: root.focused ? Theme.fg : Theme.fgDim
            }
        }
    }
}
