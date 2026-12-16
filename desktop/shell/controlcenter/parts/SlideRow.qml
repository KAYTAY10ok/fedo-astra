import QtQuick
import qs.services
import qs.components

// Slider bound to a key of the graphics profile: previewed while dragging, saved on release.
SettingRow {
    id: root

    required property string path
    property real fallback: 0
    property real from: 0
    property real to: 1
    property real step: 0.01
    property var format: v => Units.percent(v)
    readonly property real shown: slide.shown

    Slide {
        id: slide

        anchors.verticalCenter: parent.verticalCenter
        width: 220
        label: root.title
        from: root.from
        to: root.to
        step: root.step
        value: Number(Editor.value(root.path, root.fallback))
        onMoved: v => Editor.preview(root.path, v)
        onCommitted: v => Editor.commit(root.path, v)
    }

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        width: 52
        horizontalAlignment: Text.AlignRight
        kind: "mono"
        text: root.format(slide.shown)
    }
}
