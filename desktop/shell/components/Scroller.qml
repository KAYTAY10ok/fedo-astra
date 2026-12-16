import QtQuick
import qs.services

// Vertical flickable with a slim scrollbar. Children are laid out by the caller in `content`.
Flickable {
    id: root

    property real rightGap: 10

    clip: true
    contentWidth: width
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    contentHeight: contentItem.childrenRect.height
    maximumFlickVelocity: 3500

    Rectangle {
        id: bar

        parent: root
        visible: root.contentHeight > root.height + 1
        width: 4
        radius: 2
        x: root.width - width
        y: root.visibleArea.yPosition * root.height
        height: Math.max(28, root.visibleArea.heightRatio * root.height)
        color: area.pressed || area.containsMouse ? Theme.fgDim : Theme.lineStrong
        opacity: root.moving || area.containsMouse || area.pressed ? 1 : 0.55

        MouseArea {
            id: area

            property real grab: 0

            anchors.fill: parent
            anchors.leftMargin: -8
            anchors.rightMargin: -2
            hoverEnabled: true
            preventStealing: true
            onPressed: mouse => grab = mouse.y
            onPositionChanged: mouse => {
                if (!pressed)
                    return;
                const span = root.height - bar.height;
                const y = Math.max(0, Math.min(span, bar.y + mouse.y - grab));
                root.contentY = y / span * (root.contentHeight - root.height);
            }
        }
    }
}
