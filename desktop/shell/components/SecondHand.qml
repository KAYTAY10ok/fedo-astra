import QtQuick
import qs.services

// Holds the shared clock at one tick per second for as long as it is active and visible.
Item {
    id: root

    property bool active: true
    property bool held: false
    readonly property bool wanted: active && visible

    onWantedChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held)
            Clock.secondUsers--;
    }

    function sync(): void {
        if (wanted === held)
            return;
        held = wanted;
        Clock.secondUsers += held ? 1 : -1;
    }
}
