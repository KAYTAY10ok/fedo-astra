pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import "catalog.js" as Catalog
import "kinds"

// Places one widget of the profile on a screen and loads it. Nothing is created for a widget
// that is switched off or meant for another screen.
Item {
    id: root

    required property var entry
    required property var screen
    property bool editing: false
    property bool suspended: false
    readonly property var kind: entry.id ? Catalog.kind(entry.id) : null
    readonly property bool wanted: kind !== null && entry.enabled !== false && Board.onScreen(entry, screen.name)
    readonly property bool interactive: wanted && kind.interactive === true
    readonly property bool typing: wanted && (view.item as Tile)?.typing === true
    readonly property rect box: wanted ? Board.rect(entry, screen.width, screen.height) : Qt.rect(0, 0, 0, 0)
    readonly property Region zone: Region {
        item: root
    }

    x: box.x
    y: box.y
    width: box.width
    height: box.height
    visible: wanted
    opacity: view.status === Loader.Ready ? 1 : 0

    Behavior on opacity {
        NumberAnimation {
            duration: Theme.slow
        }
    }

    Loader {
        id: view

        anchors.fill: parent
        enabled: !root.editing
        onStatusChanged: {
            if (status === Loader.Error)
                console.warn("Widget " + root.entry.id + " could not be loaded");
        }
    }

    Binding {
        target: view.item
        when: view.status === Loader.Ready
        property: "entry"
        value: root.entry
    }

    Binding {
        target: view.item
        when: view.status === Loader.Ready
        property: "live"
        value: !root.suspended
    }

    readonly property string file: wanted ? "kinds/" + kind.file + ".qml" : ""

    onFileChanged: reload()
    Component.onCompleted: reload()

    function reload(): void {
        if (file === "")
            view.source = "";
        else
            view.setSource(file, { entry: entry, live: !suspended });
    }
}
