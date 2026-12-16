pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property bool blurred: Editor.value("hyprland.blur.enabled", true) === true
    readonly property var variants: [
        { id: "kawase", name: "Classique" }, { id: "frost", name: "Givre" }, { id: "haze", name: "Brume" }, { id: "acrylic", name: "Acrylique" },
        { id: "prism", name: "Prisme" }, { id: "water", name: "Eau" }, { id: "ripple", name: "Ondes" }, { id: "drops", name: "Gouttes" },
        { id: "aurora", name: "Aurore" }, { id: "heat_shimmer", name: "Air chaud" }, { id: "fluid_jar", name: "Fluide" }
    ]

    title: "Transparence et flou"
    detail: "Les curseurs agissent en direct sur les fenêtres ouvertes ; la valeur est enregistrée quand vous relâchez."

    Group {
        title: "Opacité des fenêtres"
        note: "Les vidéos, les images et les navigateurs restent opaques. Les terminaux gèrent leur propre transparence pour que le texte reste net."

        SlideRow {
            title: "Fenêtre active"
            path: "hyprland.active_opacity"
            fallback: 1
            from: 0.4
        }

        SlideRow {
            title: "Fenêtres inactives"
            path: "hyprland.inactive_opacity"
            fallback: 1
            from: 0.4
        }

        SlideRow {
            title: "Plein écran"
            path: "hyprland.fullscreen_opacity"
            fallback: 1
            from: 0.4
        }

        SlideRow {
            title: "Fond des terminaux"
            detail: "Appliqué quand vous relâchez le curseur."
            path: "hyprland.terminal_opacity"
            fallback: 0.8
            from: 0.2
        }

        SettingRow {
            title: "Panneaux de l'interface"
            detail: "Barre, dock, menus et cette fenêtre."

            Slide {
                id: panels

                anchors.verticalCenter: parent.verticalCenter
                width: 220
                label: "Opacité des panneaux"
                from: 0.4
                step: 0.01
                value: Prefs.get("panelOpacity")
                onMoved: v => Prefs.set("panelOpacity", v)
                onCommitted: v => Prefs.set("panelOpacity", v)
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                width: 52
                horizontalAlignment: Text.AlignRight
                kind: "mono"
                text: Units.percent(panels.shown)
            }
        }
    }

    Group {
        title: "Flou d'arrière-plan"

        SwitchRow {
            title: "Flouter ce qui est derrière les fenêtres"
            path: "hyprland.blur.enabled"
            fallback: true
        }

        SlideRow {
            enabled: root.blurred
            title: "Rayon"
            path: "hyprland.blur.size"
            fallback: 7
            from: 1
            to: 20
            step: 1
            format: v => Math.round(v) + " px"
        }

        SlideRow {
            enabled: root.blurred
            title: "Passes"
            detail: "Plus de passes donnent un flou plus doux, mais coûtent plus à la carte graphique."
            path: "hyprland.blur.passes"
            fallback: 3
            from: 1
            to: 6
            step: 1
            format: v => String(Math.round(v))
        }

        SlideRow {
            enabled: root.blurred
            title: "Grain"
            path: "hyprland.blur.noise"
            fallback: 0.02
            to: 0.2
            step: 0.005
            format: v => (v * 100).toFixed(1).replace(".", ",") + " %"
        }

        SlideRow {
            enabled: root.blurred
            title: "Contraste"
            path: "hyprland.blur.contrast"
            fallback: 1
            to: 2
            step: 0.05
        }

        SlideRow {
            enabled: root.blurred
            title: "Luminosité"
            path: "hyprland.blur.brightness"
            fallback: 0.9
            to: 2
            step: 0.05
        }

        SlideRow {
            enabled: root.blurred
            title: "Vibrance"
            path: "hyprland.blur.vibrancy"
            fallback: 0.15
            step: 0.01
        }
    }

    Group {
        title: "Matière du flou"
        inset: 14
        note: "Les matières animées (Eau, Ondes, Gouttes, Aurore, Air chaud, Fluide) sollicitent la carte graphique en permanence."

        Flow {
            width: parent.width
            spacing: 8

            Repeater {
                model: root.variants

                Btn {
                    required property var modelData

                    size: 32
                    enabled: root.blurred
                    kind: Editor.value("hyprland.blur.variant", "kawase") === modelData.id ? "primary" : "normal"
                    text: modelData.name
                    onClicked: Editor.commit("hyprland.blur.variant", modelData.id)
                }
            }
        }
    }
}
