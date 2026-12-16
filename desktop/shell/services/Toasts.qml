pragma Singleton
import QtQuick
import Quickshell

// Short messages of the shell itself. They share the notification surface but are never stored.
Singleton {
    id: root

    property var items: []
    property int nextId: 1

    function push(kind: string, title: string, body: string): void {
        const entry = { id: nextId++, kind: kind, title: title, body: body };
        items = [...items.slice(-3), entry];
        if (!expiry.running)
            expiry.restart();
    }

    function info(title: string, body: string): void {
        push("info", title, body || "");
    }

    function success(title: string, body: string): void {
        push("ok", title, body || "");
    }

    function error(title: string, body: string): void {
        console.warn("toast:", title, "-", body);
        push("error", title, body || "");
    }

    function dismiss(id: int): void {
        items = items.filter(t => t.id !== id);
    }

    Timer {
        id: expiry

        interval: 5200
        repeat: root.items.length > 1
        onTriggered: {
            root.items = root.items.slice(1);
            if (root.items.length > 0)
                restart();
        }
    }
}
