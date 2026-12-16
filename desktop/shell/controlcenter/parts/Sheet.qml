pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// Modal panel shown over the whole window. It is created in a page and lives in the content
// item of that page's window, so that scrolling or clipping never affects it.
Item {
    id: root

    property bool open: false
    property string title: ""
    property string detail: ""
    property real sheetWidth: 440
    property real sheetHeight: frame.implicitHeight
    property bool busy: false
    property alias actions: buttons.data
    default property alias content: body.data
    readonly property Item host: Window.contentItem
    signal closed

    function show(): void {
        open = true;
    }

    function close(): void {
        if (busy || !open)
            return;
        open = false;
        closed();
    }

    visible: false

    FocusScope {
        id: layer

        parent: root.host ?? root
        anchors.fill: parent
        z: 100
        visible: opacity > 0
        enabled: root.open
        opacity: root.open ? 1 : 0
        Keys.onEscapePressed: root.close()
        onEnabledChanged: {
            if (enabled)
                forceActiveFocus();
        }

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.fast
            }
        }

        Rectangle {
            anchors.fill: parent
            color: Theme.scrim
        }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.AllButtons
            onClicked: root.close()
            onWheel: wheel => wheel.accepted = true
        }

        Rectangle {
            id: frame

            anchors.centerIn: parent
            anchors.verticalCenterOffset: root.open ? 0 : 10
            width: Math.min(root.sheetWidth, parent.width - 40)
            height: Math.min(root.sheetHeight, parent.height - 40)
            implicitHeight: head.height + body.childrenRect.height + foot.height + 20 + (body.childrenRect.height > 0 ? 18 : 0) + 20
            radius: Theme.radiusPanel
            color: Theme.bgAlt
            border.width: 1
            border.color: Theme.lineStrong

            Behavior on anchors.verticalCenterOffset {
                NumberAnimation {
                    duration: Theme.normal
                    easing.type: Easing.OutCubic
                }
            }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.AllButtons
            }

            Column {
                id: head

                x: 22
                y: 20
                width: parent.width - 44
                spacing: 6

                Txt {
                    width: parent.width
                    kind: "heading"
                    size: 16
                    text: root.title
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    wrapMode: Text.Wrap
                    kind: "dim"
                    size: 12
                    lineHeight: 1.2
                    text: root.detail
                }
            }

            FocusScope {
                id: body

                x: 22
                anchors.top: head.bottom
                anchors.topMargin: 18
                anchors.bottom: foot.top
                width: parent.width - 44
                focus: true
            }

            Item {
                id: foot

                x: 22
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 20
                width: parent.width - 44
                height: 54

                Row {
                    id: buttons

                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    spacing: 8
                }
            }
        }
    }
}
