pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property bool shownDock: Editor.value("shell.dock.enabled", true) === true
    readonly property var favorites: Prefs.get("dockFavorites")

    title: "Dock"
    detail: "Applications favorites et applications ouvertes."

    function move(index: int, by: int): void {
        const next = [...favorites];
        const [item] = next.splice(index, 1);
        next.splice(index + by, 0, item);
        Prefs.set("dockFavorites", next);
    }

    Group {
        title: "Aspect"

        SwitchRow {
            title: "Afficher le dock"
            path: "shell.dock.enabled"
            fallback: true
        }

        SlideRow {
            enabled: root.shownDock
            title: "Taille des icônes"
            path: "shell.dock.size"
            fallback: 48
            from: 28
            to: 96
            step: 2
            format: v => Math.round(v) + " px"
        }

        ChoiceRow {
            enabled: root.shownDock
            title: "Position"
            path: "shell.dock.position"
            fallback: "bottom"
            options: [{ id: "left", name: "À gauche" }, { id: "bottom", name: "En bas" }, { id: "right", name: "À droite" }]
        }

        SwitchRow {
            enabled: root.shownDock
            title: "Masquer automatiquement"
            path: "shell.dock.autohide"
        }

        SwitchRow {
            enabled: root.shownDock
            title: "Agrandir les icônes au survol"
            checked: Prefs.get("dockMagnify")
            onSwitched: on => Prefs.set("dockMagnify", on)
        }
    }

    Group {
        title: "Favoris"
        note: "Pour ajouter une application, ouvrez-la puis faites un clic droit sur son icône dans le dock."

        Repeater {
            model: root.favorites

            SettingRow {
                id: favorite

                required property string modelData
                required property int index
                readonly property var entry: Apps.find(modelData)

                minimum: 46
                title: entry ? entry.name : modelData
                detail: entry ? "" : "Application absente de cette machine"

                AppIcon {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 26
                    name: favorite.title
                    source: Apps.iconFor(favorite.modelData)
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    icon: "up"
                    tip: "Monter"
                    enabled: favorite.index > 0
                    onClicked: root.move(favorite.index, -1)
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    icon: "down"
                    tip: "Descendre"
                    enabled: favorite.index < root.favorites.length - 1
                    onClicked: root.move(favorite.index, 1)
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    icon: "trash"
                    tip: "Retirer du dock"
                    onClicked: Prefs.set("dockFavorites", root.favorites.filter(id => id !== favorite.modelData))
                }
            }
        }

        SettingRow {
            visible: root.favorites.length === 0
            title: "Aucun favori"
        }
    }
}
