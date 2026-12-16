import QtQuick
import qs.services
import qs.components

// Exclusive choice between a few values, bound to the graphics profile when `path` is set.
SettingRow {
    id: root

    property string path: ""
    property var options: []
    property var fallback
    property var value: path !== "" ? Editor.value(path, fallback) : undefined
    signal chosen(var id)

    Segmented {
        anchors.verticalCenter: parent.verticalCenter
        options: root.options
        value: root.value
        onChosen: id => {
            if (root.path !== "")
                Editor.commit(root.path, id);
            root.chosen(id);
        }
    }
}
