import QtQuick
import Quickshell
import qs.services

// Creates a surface when it is wanted and destroys it once its exit animation is over.
LazyLoader {
    id: root

    required property bool wanted
    property bool lingering: false
    readonly property Timer reaper: Timer {
        interval: Theme.normal + 80
        running: !root.wanted && root.lingering
        onTriggered: root.lingering = false
    }

    active: wanted || lingering
    onWantedChanged: {
        if (wanted)
            lingering = true;
    }
    Component.onCompleted: {
        if (wanted)
            lingering = true;
    }
}
