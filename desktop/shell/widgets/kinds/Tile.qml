import QtQuick
import qs.services
import qs.components
import "../catalog.js" as Catalog

// Base of every desktop widget: the translucent frame, an optional header, and `live`, which is
// false while nobody can see the widget. Timers and processes must stop when it is false.
Item {
    id: root

    required property var entry
    property bool live: true
    // Set by a widget that shows a text field: the desktop layer then accepts the keyboard after a click.
    property bool typing: false
    property string icon: ""
    property string title: ""
    property string note: ""
    property int inset: 16
    default property alias content: body.data
    readonly property bool framed: option("frame") !== false
    readonly property bool headed: title !== "" && height >= 64
    readonly property alias body: body

    function option(key: string): var {
        return Catalog.value(entry, key);
    }

    Rectangle {
        anchors.fill: parent
        visible: root.framed
        radius: Theme.radiusCard
        // Dark text needs more body behind it: wallpapers are often darker than a light surface.
        color: Theme.alpha(Theme.bg, Theme.dark ? root.option("opacity") : Math.sqrt(root.option("opacity")))
        border.width: 1
        border.color: Theme.lineStrong
    }

    Item {
        id: head

        visible: root.headed
        x: root.inset
        y: root.inset - 3
        width: parent.width - root.inset * 2
        height: 18

        Icon {
            id: glyph

            anchors.verticalCenter: parent.verticalCenter
            visible: root.icon !== ""
            name: root.icon || "info"
            size: 15
            color: Theme.fgDim
        }

        Txt {
            anchors.left: glyph.visible ? glyph.right : parent.left
            anchors.leftMargin: glyph.visible ? 8 : 0
            anchors.right: aside.left
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            size: 12
            color: Theme.fgDim
            text: root.title
        }

        Txt {
            id: aside

            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            kind: "mono"
            size: 11
            color: Theme.fgDim
            text: root.note
        }
    }

    Item {
        id: body

        x: root.inset
        y: root.headed ? head.y + head.height + 8 : root.inset
        width: parent.width - root.inset * 2
        height: parent.height - y - root.inset + (root.headed ? 2 : 0)
        clip: true
    }
}
