pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

Column {
    id: root

    property bool showInputs: true
    property bool showStreams: true

    spacing: 14

    Txt {
        visible: !Audio.available
        width: parent.width
        wrapMode: Text.Wrap
        kind: "dim"
        text: "Aucune sortie audio : PipeWire n'est pas démarré ou aucun périphérique n'est branché."
    }

    component VolumeRow: Item {
        id: row

        property var node: null
        property string glyph: "volume"
        property string mutedGlyph: "volume-off"
        property string caption: ""
        readonly property bool usable: node !== null && node.ready && node.audio !== null
        readonly property bool muted: usable && node.audio.muted

        width: root.width
        height: caption !== "" ? 46 : 28

        Txt {
            visible: row.caption !== ""
            width: parent.width
            kind: "caption"
            text: row.caption
        }

        IconButton {
            id: mute

            anchors.bottom: parent.bottom
            size: 28
            icon: row.muted ? row.mutedGlyph : row.glyph
            tip: row.muted ? "Rétablir le son" : "Couper le son"
            enabled: row.usable
            onClicked: Audio.toggleMute(row.node)
        }

        Slide {
            anchors.left: mute.right
            anchors.leftMargin: 8
            anchors.right: amount.left
            anchors.rightMargin: 8
            anchors.verticalCenter: mute.verticalCenter
            enabled: row.usable
            to: Math.max(Audio.limit, 1)
            step: 0.01
            label: row.caption || "Volume"
            value: row.usable && !row.muted ? row.node.audio.volume : 0
            onMoved: v => Audio.setVolume(row.node, v)
        }

        Txt {
            id: amount

            anchors.right: parent.right
            anchors.verticalCenter: mute.verticalCenter
            width: 40
            horizontalAlignment: Text.AlignRight
            kind: "mono"
            text: row.usable ? Units.percent(row.node.audio.volume) : "—"
        }
    }

    Column {
        visible: Audio.available
        width: parent.width
        spacing: 6

        Txt {
            kind: "label"
            text: "Sortie"
        }

        VolumeRow {
            node: Audio.sink
        }

        Repeater {
            model: Audio.sinks.length > 1 ? Audio.sinks : []

            ListRow {
                required property var modelData

                width: root.width
                implicitHeight: 34
                selected: modelData === Audio.sink
                icon: /head|casque/i.test(Audio.label(modelData)) ? "headphones" : "volume-low"
                title: Audio.label(modelData)
                onClicked: Audio.setDefaultSink(modelData)
            }
        }

        Txt {
            visible: Audio.sinks.length === 1
            kind: "caption"
            width: parent.width
            text: Audio.label(Audio.sink)
        }
    }

    Column {
        visible: root.showInputs && Audio.source !== null
        width: parent.width
        spacing: 6

        Txt {
            kind: "label"
            text: "Entrée"
        }

        VolumeRow {
            node: Audio.source
            glyph: "mic"
            mutedGlyph: "mic-off"
        }

        Repeater {
            model: Audio.sources.length > 1 ? Audio.sources : []

            ListRow {
                required property var modelData

                width: root.width
                implicitHeight: 34
                selected: modelData === Audio.source
                icon: "mic"
                title: Audio.label(modelData)
                onClicked: Audio.setDefaultSource(modelData)
            }
        }
    }

    Column {
        visible: root.showStreams && Audio.streams.length > 0
        width: parent.width
        spacing: 8

        Txt {
            kind: "label"
            text: "Applications"
        }

        Repeater {
            model: Audio.streams

            VolumeRow {
                required property var modelData

                node: modelData
                caption: Audio.streamLabel(modelData)
            }
        }
    }
}
