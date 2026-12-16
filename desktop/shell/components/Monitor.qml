import QtQuick
import qs.services

// Keeps the SysInfo topics it names up to date while `active`.
Item {
    id: root

    property var topics: []
    property bool active: true
    property var held: []

    onActiveChanged: sync()
    onTopicsChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held.length > 0)
            SysInfo.release(held);
    }

    function sync(): void {
        const next = active ? topics : [];
        const old = held;
        held = next;
        if (next.length > 0)
            SysInfo.acquire(next);
        if (old.length > 0)
            SysInfo.release(old);
    }
}
