pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Hyprland
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property string layout: Editor.value("hyprland.layout", "dwindle")
    readonly property bool floating: Editor.value("hyprland.float_by_default", false) === true
    readonly property var layouts: [
        { id: "dwindle", name: "Spirale", detail: "Chaque fenêtre partage l'espace de la précédente, comme une suite de Fibonacci." },
        { id: "master", name: "Maître", detail: "Une grande fenêtre à gauche, les autres empilées à droite." },
        { id: "scrolling", name: "Défilement", detail: "Des colonnes qui dépassent de l'écran et défilent horizontalement." },
        { id: "monocle", name: "Monocle", detail: "Une seule fenêtre à la fois, en pleine surface." }
    ]

    title: "Espaces et dispositions"
    detail: "Comment les fenêtres se placent lorsqu'elles s'ouvrent. Le changement est immédiat et les fenêtres ouvertes sont conservées."

    Grid {
        id: grid

        width: parent.width
        columns: 2
        spacing: 14

        Repeater {
            model: root.layouts

            Rectangle {
                id: option

                required property var modelData
                readonly property bool current: modelData.id === root.layout

                width: (grid.width - grid.spacing) / 2
                height: 122
                radius: Theme.radiusCard
                color: current ? Theme.cardActive : Theme.card
                border.width: 1
                border.color: current ? Theme.fgDim : Theme.line
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.name
                Accessible.checked: current
                Keys.onReturnPressed: Editor.commit("hyprland.layout", modelData.id)

                HoverFill {
                    area: area
                }

                LayoutDiagram {
                    id: drawing

                    x: 14
                    anchors.verticalCenter: parent.verticalCenter
                    width: 150
                    height: 92
                    layout: option.modelData.id
                    gapIn: 5
                    gapOut: 2
                    rounding: 5
                }

                Column {
                    anchors.left: drawing.right
                    anchors.leftMargin: 16
                    anchors.right: parent.right
                    anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5

                    Row {
                        spacing: 8

                        Txt {
                            font.weight: Font.DemiBold
                            text: option.modelData.name
                        }

                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: option.current
                            name: "check"
                            size: 14
                        }
                    }

                    Txt {
                        width: parent.width
                        wrapMode: Text.Wrap
                        kind: "caption"
                        lineHeight: 1.15
                        text: option.modelData.detail
                    }
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Editor.commit("hyprland.layout", option.modelData.id)
                }
            }
        }
    }

    Group {
        title: "Fenêtres"

        SwitchRow {
            title: "Ouvrir les fenêtres en mode flottant"
            detail: "Elles se superposent librement, comme sur un bureau classique."
            path: "hyprland.float_by_default"
        }

        SwitchRow {
            title: "Assombrir les fenêtres inactives"
            path: "hyprland.dim_inactive"
        }
    }

    Group {
        visible: Hypr.available
        title: "Espaces de travail ouverts"
        actions: Btn {
            size: 26
            kind: "ghost"
            icon: "overview"
            text: "Vue d'ensemble"
            onClicked: Ui.toggle("overview", null, -1)
        }

        Repeater {
            model: Hyprland.workspaces.values.filter(w => w.id > 0)

            SettingRow {
                id: space

                required property var modelData

                minimum: 44
                title: "Espace " + modelData.name
                detail: {
                    const names = modelData.toplevels.values.map(t => t.title).filter(t => t);
                    return names.length > 0 ? names.join(" · ") : "Vide";
                }

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    kind: "caption"
                    text: space.modelData.monitor ? space.modelData.monitor.name : ""
                }

                Btn {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    text: space.modelData.active ? "Affiché" : "Afficher"
                    enabled: !space.modelData.active
                    onClicked: Hypr.focusWorkspace(space.modelData.name)
                }
            }
        }
    }
}
