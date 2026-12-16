import QtQuick
import qs.services
import qs.components

Item {
    id: root

    required property var dock
    required property var modelData
    readonly property string title: modelData.entry ? modelData.entry.name : modelData.id
    readonly property bool running: modelData.windows.length > 0
    readonly property bool focused: modelData.windows.some(w => w.activated)
    // Distance between the pointer and this icon, in icons, drives the magnification.
    property real zoom: {
        if (!dock.magnify || dock.pointer < 0)
            return 1;
        const here = mapToItem(null, width / 2, height / 2);
        const d = Math.abs(dock.pointer - (dock.vertical ? here.y : here.x)) / (dock.unit * 1.5);
        return d >= 1 ? 1 : 1 + dock.growth * Math.pow(Math.cos(d * Math.PI / 2), 2);
    }

    width: dock.vertical ? dock.unit : dock.unit * zoom
    height: dock.vertical ? dock.unit * zoom : dock.unit
    Accessible.role: Accessible.Button
    Accessible.name: title

    Behavior on zoom {
        NumberAnimation {
            duration: Theme.animated ? 90 : 0
        }
    }

    AppIcon {
        size: root.dock.unit * root.zoom * 0.9
        x: root.dock.side === "left" ? root.dock.unit * 0.05 : root.dock.side === "right" ? parent.width - width - root.dock.unit * 0.05 : (parent.width - width) / 2
        y: root.dock.vertical ? (parent.height - height) / 2 : parent.height - height - root.dock.unit * 0.05
        source: root.modelData.entry ? Apps.icon(root.modelData.entry.icon) : Apps.iconFor(root.modelData.id)
        name: root.title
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

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onClicked: mouse => {
            if (mouse.button === Qt.RightButton)
                root.dock.menuFor = { item: root.modelData, at: root.mapToItem(null, root.width / 2, root.height / 2) };
            else if (mouse.button === Qt.MiddleButton && root.modelData.entry)
                Apps.launch(root.modelData.entry);
            else
                root.dock.activate(root.modelData);
        }
    }

    Tip {
        text: root.title
        shown: area.containsMouse && root.dock.menuFor === null
        above: true
    }
}
