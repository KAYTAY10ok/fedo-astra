pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property string current: Editor.value("hyprland.animations", "smooth")
    readonly property var presets: [
        { id: "cinematic", name: "Cinématique", detail: "Mouvements amples, longs ralentis, fondus entre les espaces." },
        { id: "smooth", name: "Fluide", detail: "Glissements doux et réguliers, sans rebond." },
        { id: "snappy", name: "Vif", detail: "Courtes, nettes : l'interface répond tout de suite." },
        { id: "minimal", name: "Discret", detail: "Fondus très brefs, aucun déplacement." },
        { id: "off", name: "Aucune", detail: "Les fenêtres apparaissent immédiatement." }
    ]

    title: "Animations"
    detail: "Le choix s'applique aussitôt : ouvrez une fenêtre ou changez d'espace pour le voir."

    Group {
        title: "Fenêtres et espaces de travail"
        inset: 6

        Repeater {
            model: root.presets

            ListRow {
                id: preset

                required property var modelData

                width: parent ? parent.width : 0
                implicitHeight: 54
                title: modelData.name
                detail: modelData.detail
                selected: modelData.id === root.current
                onClicked: Editor.commit("hyprland.animations", modelData.id)

                Icon {
                    visible: preset.selected
                    name: "check"
                    size: 17
                }
            }
        }
    }

    Group {
        title: "Interface"

        SwitchRow {
            title: "Animer la barre, le dock et les panneaux"
            detail: "Désactivé, les panneaux s'ouvrent sans transition et les widgets sont figés entre deux mesures."
            path: "shell.animations"
            fallback: true
        }
    }
}
