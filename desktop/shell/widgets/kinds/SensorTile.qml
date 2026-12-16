pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// List of named readings: [{ name, value, text, ratio }]. `ratio` (0..1) draws a bar when known.
Tile {
    id: root

    property var rows: []
    property string missing: "Aucun capteur disponible"
    readonly property int line: 24

    Column {
        width: parent.width

        Repeater {
            model: root.rows.slice(0, Math.max(1, Math.floor(root.body.height / root.line)))

            Item {
                id: row

                required property var modelData
                readonly property bool gauged: modelData.ratio !== undefined && root.body.width > 190

                width: root.body.width
                height: root.line

                Txt {
                    width: row.gauged ? parent.width * 0.42 : parent.width - amount.width - 8
                    anchors.verticalCenter: parent.verticalCenter
                    size: 12
                    text: row.modelData.name
                }

                Meter {
                    visible: row.gauged
                    x: parent.width * 0.45
                    width: parent.width * 0.55 - amount.width - 10
                    anchors.verticalCenter: parent.verticalCenter
                    implicitHeight: 4
                    value: row.gauged ? row.modelData.ratio : 0
                }

                Txt {
                    id: amount

                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    kind: "mono"
                    text: row.modelData.text
                }
            }
        }
    }

    Txt {
        anchors.fill: parent
        visible: root.rows.length === 0
        wrapMode: Text.Wrap
        kind: "caption"
        verticalAlignment: Text.AlignVCenter
        text: root.missing
    }
}
