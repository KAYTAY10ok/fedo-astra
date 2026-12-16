import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    Player {
        anchors.fill: parent
        compact: root.body.height < 112
        coverSize: Math.min(root.body.height, 128)
        tracking: root.live && Media.active
    }
}
