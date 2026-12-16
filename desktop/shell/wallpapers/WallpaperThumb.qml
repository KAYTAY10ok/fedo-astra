import QtQuick
import Quickshell
import qs.services
import qs.components

// Slanted thumbnail: the frame is sheared and the picture sheared back.
Item {
    id: root

    required property var modelData
    required property int index
    property bool current: false
    property bool applied: false
    readonly property real slant: 0.22
    signal picked

    width: current ? 330 : 188
    height: 200
    z: current ? 2 : 1
    Accessible.role: Accessible.Button
    Accessible.name: modelData.name

    Behavior on width {
        NumberAnimation {
            duration: Theme.normal
            easing.type: Easing.OutCubic
        }
    }

    ColorQuantizer {
        depth: 0
        rescaleSize: 32
        source: root.modelData.video ? "" : picture.source
        onColorsChanged: {
            if (colors.length > 0)
                Wallpapers.setBucket(root.modelData.path, Wallpapers.bucketOf(colors[0]));
        }
    }

    Item {
        id: frame

        x: 24
        y: root.current ? 4 : 18
        width: root.width - 34
        height: root.height - y * 2
        clip: true
        transform: Matrix4x4 {
            matrix: Qt.matrix4x4(1, -root.slant, 0, root.slant * frame.height / 2, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
        }

        Rectangle {
            anchors.fill: parent
            color: Theme.surface
        }

        Image {
            id: picture

            // Overscan compensates for the corners lost to the shear.
            x: -root.slant * frame.height / 2 - 2
            width: frame.width + root.slant * frame.height + 4
            height: frame.height
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.height: 400
            source: Thumbnails.urlFor(root.modelData.path, root.modelData.video)
            transform: Matrix4x4 {
                matrix: Qt.matrix4x4(1, root.slant, 0, -root.slant * frame.height / 2, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
            }
        }

        Rectangle {
            anchors.fill: parent
            color: Theme.bg
            opacity: root.current ? 0 : area.containsMouse ? 0.12 : 0.34
        }

        Rectangle {
            anchors.fill: parent
            color: "transparent"
            border.width: root.applied ? 3 : 1
            border.color: root.applied ? Theme.accent : Theme.lineStrong
        }
    }

    Icon {
        anchors.centerIn: frame
        visible: root.modelData.video
        name: "video"
        size: 26
        color: "#ffffff"
    }

    MouseArea {
        id: area

        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.picked()
    }
}
