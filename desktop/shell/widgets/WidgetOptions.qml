pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "catalog.js" as Catalog

// Settings of one desktop widget, used by the editor on the desktop and by the settings window.
Column {
    id: root

    required property int index
    readonly property var entry: Board.entries[index] || null
    readonly property var kind: entry ? Catalog.kind(entry.id) : null

    spacing: 14

    Repeater {
        model: root.kind ? Catalog.options(root.kind) : []

        Loader {
            id: option

            required property var modelData
            readonly property var current: root.entry ? Catalog.value(root.entry, modelData.key) : undefined

            width: root.width
            sourceComponent: ({ bool: flag, real: level, apps: launchers })[modelData.type]

            Component {
                id: flag

                Item {
                    height: 26

                    Txt {
                        anchors.verticalCenter: parent.verticalCenter
                        text: option.modelData.name
                    }

                    Toggle {
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        label: option.modelData.name
                        checked: option.current === true
                        onToggled: on => Board.setOption(root.index, option.modelData.key, on)
                    }
                }
            }

            Component {
                id: level

                Column {
                    spacing: 6

                    Item {
                        width: parent.width
                        height: 18

                        Txt {
                            text: option.modelData.name
                        }

                        Txt {
                            anchors.right: parent.right
                            kind: "mono"
                            color: Theme.fgDim
                            text: Units.percent(slide.shown)
                        }
                    }

                    Slide {
                        id: slide

                        width: parent.width
                        label: option.modelData.name
                        from: option.modelData.from
                        to: option.modelData.to
                        step: 0.05
                        value: Number(option.current)
                        onCommitted: v => Board.setOption(root.index, option.modelData.key, v)
                    }
                }
            }

            Component {
                id: launchers

                Column {
                    id: apps

                    readonly property var chosen: String(option.current || "").split(",").map(s => s.trim()).filter(s => s)
                    readonly property var found: {
                        const list = filter.text.trim() ? Apps.search(filter.text) : Apps.all;
                        return [...list].sort((a, b) => Number(chosen.includes(b.id)) - Number(chosen.includes(a.id))).slice(0, 7);
                    }

                    function flip(id: string): void {
                        const next = chosen.includes(id) ? chosen.filter(c => c !== id) : [...chosen, id];
                        Board.setOption(root.index, option.modelData.key, next.join(","));
                    }

                    spacing: 6

                    Txt {
                        text: option.modelData.name
                    }

                    Txt {
                        width: parent.width
                        wrapMode: Text.Wrap
                        kind: "caption"
                        text: apps.chosen.length === 0 ? "Sans choix, ce widget suit les favoris du dock." : apps.chosen.length + (apps.chosen.length > 1 ? " applications choisies" : " application choisie")
                    }

                    Field {
                        id: filter

                        width: parent.width
                        icon: "search"
                        placeholder: "Rechercher une application"
                    }

                    Repeater {
                        model: apps.found

                        ListRow {
                            id: row

                            required property var modelData

                            width: apps.width
                            implicitHeight: 34
                            title: modelData.name
                            selected: apps.chosen.includes(modelData.id)
                            onClicked: apps.flip(modelData.id)

                            Icon {
                                visible: row.selected
                                name: "check"
                                size: 15
                            }
                        }
                    }
                }
            }
        }
    }

    Column {
        visible: Quickshell.screens.length > 1 && root.entry !== null
        width: parent.width
        spacing: 8

        Txt {
            text: "Écran"
        }

        Flow {
            width: parent.width
            spacing: 6

            Repeater {
                model: [{ id: "*", name: "Tous" }, ...Quickshell.screens.map(s => ({ id: s.name, name: s.name }))]

                Btn {
                    required property var modelData

                    size: 28
                    kind: root.entry && (root.entry.monitor || "*") === modelData.id ? "primary" : "normal"
                    text: modelData.name
                    onClicked: Board.patch(root.index, { monitor: modelData.id })
                }
            }
        }
    }
}
