pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Audio spectrum bars fed by cava.
Item {
    id: root

    property bool mirrored: false
    property real gap: 3
    property color color: Theme.accent
    property int count: Math.min(Cava.bars, Math.max(8, Math.floor(width / 9)))
    property bool held: false
    property bool active: visible

    onActiveChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held)
            Cava.users--;
    }

    function sync(): void {
        if (active === held)
            return;
        held = active;
        Cava.users += held ? 1 : -1;
    }

    function level(i: int): real {
        const n = Cava.levels.length;
        if (n === 0)
            return 0;
        const from = Math.floor(i * n / count);
        const to = Math.max(from + 1, Math.floor((i + 1) * n / count));
        let peak = 0;
        for (let k = from; k < to; k++)
            peak = Math.max(peak, Cava.levels[k]);
        return peak;
    }

    Repeater {
        model: root.count

        Rectangle {
            id: bar

            required property int index
            readonly property real slot: root.width / root.count

            x: index * slot + root.gap / 2
            width: Math.max(1, slot - root.gap)
            height: Math.max(2, root.level(index) * root.height)
            y: root.mirrored ? (root.height - height) / 2 : root.height - height
            color: root.color
            opacity: 0.45 + 0.55 * Math.min(1, height / Math.max(1, root.height))
            radius: 1
        }
    }
}
