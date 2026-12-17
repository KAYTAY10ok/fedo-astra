import QtQuick
import qs.services

// Slider with separate "moved" (while dragging) and "committed" (on release) signals.
Item {
    id: root

    property real from: 0
    property real to: 1
    property real step: 0
    property real value: 0
    property string label: ""
    property bool dragging: false
    property real draft: 0
    readonly property real shown: dragging ? draft : value
    readonly property real fraction: to > from ? Math.max(0, Math.min(1, (shown - from) / (to - from))) : 0
    signal moved(real value)
    signal committed(real value)

    implicitWidth: 180
    implicitHeight: 22
    opacity: enabled ? 1 : 0.4
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: label
    Keys.onLeftPressed: nudge(-1)
    Keys.onRightPressed: nudge(1)

    function snap(v: real): real {
        const s = step > 0 ? Math.round((v - from) / step) * step + from : v;
        return Math.max(from, Math.min(to, Number(s.toFixed(4))));
    }

    function nudge(direction: int): void {
        const v = snap(value + direction * (step > 0 ? step : (to - from) / 20));
        moved(v);
        committed(v);
    }

    Rectangle {
        id: track

        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: 5
        radius: 2.5
        color: Theme.cardActive

        Rectangle {
            width: handle.x + handle.width / 2
            height: parent.height
            radius: parent.radius
            color: Theme.accent
        }
    }

    Rectangle {
        id: handle

        width: 16
        height: 16
        radius: 8
        y: (parent.height - height) / 2
        x: root.fraction * (root.width - width)
        color: Theme.dark ? Theme.fg : "#ffffff"
        border.width: root.activeFocus || area.pressed ? 3 : 1
        border.color: root.activeFocus || area.pressed ? Theme.alpha(Theme.accent, 0.5) : Theme.lineStrong
    }

    MouseArea {
        id: area

        property int wheelRest: 0

        anchors.fill: parent
        anchors.margins: -4
        cursorShape: Qt.PointingHandCursor
        preventStealing: true

        function at(x: real): real {
            return root.snap(root.from + Math.max(0, Math.min(1, (x - 4 - 8) / (root.width - 16))) * (root.to - root.from));
        }

        onPressed: mouse => {
            root.forceActiveFocus();
            root.draft = at(mouse.x);
            root.dragging = true;
            root.moved(root.draft);
        }
        onPositionChanged: mouse => {
            const v = at(mouse.x);
            if (root.dragging && v !== root.draft) {
                root.draft = v;
                root.moved(v);
            }
        }
        onReleased: {
            root.committed(root.draft);
            settle.restart();
        }
        onCanceled: root.dragging = false
        // The wheel scrolls the page unless the slider was chosen first (click or Tab).
        onWheel: wheel => {
            if (!root.activeFocus || wheel.angleDelta.y === 0) {
                wheel.accepted = false;
                return;
            }
            wheelRest += wheel.angleDelta.y;
            const notches = wheelRest > 0 ? Math.floor(wheelRest / 120) : Math.ceil(wheelRest / 120);
            wheelRest -= notches * 120;
            if (notches !== 0)
                root.nudge(notches);
        }
    }

    // Keeps the handle in place until the owner has taken the new value into account.
    Timer {
        id: settle

        interval: 120
        onTriggered: {
            if (!area.pressed)
                root.dragging = false;
        }
    }
}
