import QtQuick
import qs.services
import qs.components

// On/off setting. With `path`, it edits that key of the graphics profile; otherwise the caller
// provides `checked` and handles `switched`.
SettingRow {
    id: root

    property string path: ""
    property bool fallback: false
    property bool checked: path !== "" && Editor.value(path, fallback) === true
    signal switched(bool on)

    Toggle {
        anchors.verticalCenter: parent.verticalCenter
        label: root.title
        checked: root.checked
        onToggled: on => {
            if (root.path !== "")
                Editor.commit(root.path, on);
            root.switched(on);
        }
    }
}
