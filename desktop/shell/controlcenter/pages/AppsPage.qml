pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property string category: ""
    readonly property var categories: [...new Set(ModuleJobs.list.map(m => m.category))].sort((a, b) => a.localeCompare(b))
    readonly property var shown: ModuleJobs.list.filter(m => (category === "" || (category === "*installed" ? m.installed : m.category === category)) && matches(m))

    title: "Applications"
    detail: "Modules facultatifs. La source et l'empreinte de la clé sont affichées avant toute installation."
    maxWidth: 1000
    Component.onCompleted: ModuleJobs.refresh()

    function matches(module: var): bool {
        const q = filter.text.trim().toLowerCase();
        return q === "" || (module.name + " " + module.description + " " + module.packages.join(" ")).toLowerCase().includes(q);
    }

    Group {
        title: "Navigateur par défaut"
        inset: 6

        BrowserChooser {
            width: parent.width
        }
    }

    Column {
        width: parent.width
        spacing: 12

        Item {
            width: parent.width
            height: filter.height

            Txt {
                x: 4
                anchors.verticalCenter: parent.verticalCenter
                kind: "label"
                text: "Catalogue"
            }

            Field {
                id: filter

                anchors.right: parent.right
                width: 240
                icon: "search"
                placeholder: "Filtrer le catalogue"
            }
        }

        Flow {
            width: parent.width
            spacing: 6

            Repeater {
                model: [{ id: "", name: "Tout" }, { id: "*installed", name: "Installés" }, ...root.categories.map(c => ({ id: c, name: c }))]

                Btn {
                    required property var modelData

                    size: 28
                    kind: root.category === modelData.id ? "primary" : "normal"
                    text: modelData.name
                    onClicked: root.category = modelData.id
                }
            }
        }

        Banner {
            visible: ModuleJobs.error !== ""
            width: parent.width
            kind: "danger"
            text: ModuleJobs.error
        }

        Repeater {
            model: root.shown

            ModuleCard {
                required property var modelData

                width: parent ? parent.width : 0
                module: modelData
            }
        }

        Txt {
            visible: root.shown.length === 0 && ModuleJobs.error === ""
            kind: "dim"
            text: ModuleJobs.loading && !ModuleJobs.loaded ? "Lecture du catalogue…" : ModuleJobs.list.length === 0 ? "Le catalogue est vide." : "Aucun module ne correspond."
        }
    }
}
