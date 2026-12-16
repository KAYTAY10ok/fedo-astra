import QtQuick
import Quickshell
import qs.services

// Tooltip in its own popup surface, so that it is never clipped by a slim bar.
Item {
    id: root

    property string text: ""
    property bool shown: false
    property bool due: false
    property bool above: false

    anchors.fill: parent
    onShownChanged: {
        due = false;
        if (shown && text !== "")
            delay.restart();
        else
            delay.stop();
    }

    Timer {
        id: delay

        interval: 550
        onTriggered: root.due = true
    }

    LazyLoader {
        active: root.due && root.shown

        PopupWindow {
            anchor.item: root
            anchor.edges: root.above ? Edges.Top : Edges.Bottom
            anchor.gravity: root.above ? Edges.Top : Edges.Bottom
            anchor.margins.bottom: root.above ? 0 : -6
            anchor.margins.top: root.above ? -6 : 0
            color: "transparent"
            visible: true
            implicitWidth: label.implicitWidth + 20
            implicitHeight: label.implicitHeight + 12

            Rectangle {
                anchors.fill: parent
                radius: Theme.radius
                color: Theme.alpha(Theme.bgAlt, 0.96)
                border.width: 1
                border.color: Theme.line

                Txt {
                    id: label

                    anchors.centerIn: parent
                    kind: "caption"
                    color: Theme.fg
                    text: root.text
                }
            }
        }
    }
}
