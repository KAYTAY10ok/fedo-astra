pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../../controlcenter/parts"

Step {
    id: root

    property string category: ""
    readonly property var categories: [...new Set(ModuleJobs.list.map(m => m.category))].sort((a, b) => a.localeCompare(b))

    Component.onCompleted: ModuleJobs.refresh()
    onCategoriesChanged: {
        if (category === "" && categories.length > 0)
            category = categories.includes("Navigateurs") ? "Navigateurs" : categories[0];
    }

    Flow {
        width: parent.width
        spacing: 6

        Repeater {
            model: root.categories

            Btn {
                required property string modelData

                size: 28
                kind: root.category === modelData ? "primary" : "normal"
                text: modelData
                onClicked: root.category = modelData
            }
        }
    }

    Banner {
        visible: ModuleJobs.error !== ""
        width: parent.width
        kind: "danger"
        text: ModuleJobs.error
    }

    Column {
        width: parent.width
        spacing: 12

        Repeater {
            model: ModuleJobs.list.filter(m => m.category === root.category)

            ModuleCard {
                required property var modelData

                width: parent ? parent.width : 0
                module: modelData
            }
        }
    }

    Txt {
        visible: ModuleJobs.list.length === 0 && ModuleJobs.error === ""
        kind: "dim"
        text: ModuleJobs.loaded ? "Le catalogue est vide." : "Lecture du catalogue…"
    }
}
