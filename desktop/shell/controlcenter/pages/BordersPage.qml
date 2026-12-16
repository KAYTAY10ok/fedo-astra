import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property bool shadowed: Editor.value("hyprland.shadow.enabled", true) === true

    title: "Bordures et espaces"
    detail: "Les curseurs agissent en direct sur les fenêtres ouvertes ; la valeur est enregistrée quand vous relâchez."

    Rectangle {
        width: parent.width
        height: 168
        radius: Theme.radiusCard
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        LayoutDiagram {
            anchors.centerIn: parent
            width: 300
            height: parent.height
            layout: Editor.value("hyprland.layout", "dwindle")
            gapIn: gapsIn.shown * 2
            gapOut: gapsOut.shown
            rounding: radius.shown
            stroke: border.shown
        }
    }

    Group {
        title: "Espaces"

        SlideRow {
            id: gapsIn

            title: "Entre les fenêtres"
            path: "hyprland.gaps_in"
            fallback: 6
            to: 40
            step: 1
            format: v => Math.round(v) + " px"
        }

        SlideRow {
            id: gapsOut

            title: "Autour de l'écran"
            path: "hyprland.gaps_out"
            fallback: 14
            to: 80
            step: 1
            format: v => Math.round(v) + " px"
        }
    }

    Group {
        title: "Contour"
        note: "La couleur du contour suit la couleur d'accent."

        SlideRow {
            id: border

            title: "Épaisseur"
            path: "hyprland.border_size"
            fallback: 1
            to: 6
            step: 1
            format: v => Math.round(v) + " px"
        }

        SlideRow {
            id: radius

            title: "Arrondi des angles"
            path: "hyprland.rounding"
            fallback: 8
            to: 30
            step: 1
            format: v => Math.round(v) + " px"
        }
    }

    Group {
        title: "Ombres"

        SwitchRow {
            title: "Ombre portée"
            path: "hyprland.shadow.enabled"
            fallback: true
        }

        SlideRow {
            enabled: root.shadowed
            title: "Étendue"
            path: "hyprland.shadow.range"
            fallback: 18
            to: 60
            step: 1
            format: v => Math.round(v) + " px"
        }

        SlideRow {
            enabled: root.shadowed
            title: "Netteté"
            detail: "Une valeur haute concentre l'ombre près de la fenêtre."
            path: "hyprland.shadow.render_power"
            fallback: 3
            from: 1
            to: 4
            step: 1
            format: v => String(Math.round(v))
        }
    }
}
