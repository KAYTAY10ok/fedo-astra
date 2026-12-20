import QtQuick
import qs.services
import qs.components

// One slot of the dock: a cell of constant size whose tile is magnified by a transform, so that
// the layout, the plate and the input mask never move under the pointer.
Item {
    id: root

    required property var dock
    // A shell glyph, or else an application icon.
    property string glyph: ""
    property string source: ""
    property string label: ""
    property int buttons: Qt.LeftButton
    readonly property bool hovered: area.containsMouse
    signal tapped(int button)

    // Centre of the slot along the dock, from its resting place in the layout.
    readonly property real center: dock.origin + (dock.vertical ? y : x) + dock.unit / 2
    property real zoom: {
        if (!dock.magnify || dock.pointer < 0)
            return 1;
        const d = Math.abs(dock.pointer - center) / (dock.unit * 1.5);
        return d >= 1 ? 1 : 1 + dock.growth * Math.pow(Math.cos(d * Math.PI / 2), 2);
    }

    width: dock.unit
    height: dock.unit
    z: zoom
    Accessible.role: Accessible.Button
    Accessible.name: label

    Behavior on zoom {
        NumberAnimation {
            duration: 90
            easing.type: Easing.OutCubic
        }
    }

    Rectangle {
        id: tile

        anchors.centerIn: parent
        width: Math.round(root.dock.unit * 0.86)
        height: width
        radius: width * 0.26
        color: Theme.card
        border.width: 1
        border.color: Theme.line
        antialiasing: true

        // Grows away from the screen edge the dock is attached to.
        transform: Scale {
            origin.x: root.dock.side === "left" ? 0 : root.dock.side === "right" ? tile.width : tile.width / 2
            origin.y: root.dock.vertical ? tile.height / 2 : tile.height
            xScale: root.zoom
            yScale: root.zoom
        }

        HoverFill {
            area: area
        }

        Icon {
            visible: root.glyph !== ""
            anchors.centerIn: parent
            name: root.glyph || "apps"
            size: Math.round(tile.width * 0.52)
        }

        AppIcon {
            visible: root.glyph === ""
            anchors.centerIn: parent
            // Sharp at full magnification.
            size: Math.round(tile.width * 0.74)
            source: root.glyph === "" ? root.source : ""
            name: root.label
        }
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: root.buttons
        onClicked: mouse => root.tapped(mouse.button)
    }

    // Placed past the magnified tile, so that the tooltip does not cover it.
    Item {
        anchors.fill: parent
        anchors.topMargin: root.dock.vertical ? 0 : -root.dock.unit * root.dock.growth

        Tip {
            text: root.label
            shown: area.containsMouse && root.dock.menuFor === null
            above: true
        }
    }
}
