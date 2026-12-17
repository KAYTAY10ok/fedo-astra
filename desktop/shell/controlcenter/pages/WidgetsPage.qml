pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import qs.widgets
import "../../widgets/catalog.js" as Catalog
import "../parts"

Page {
    id: root

    title: "Widgets"
    detail: "Les widgets vivent sur le bureau, derrière les fenêtres. Ceux qui sont désactivés ou entièrement cachés ne consomment rien."

    actions: Btn {
        kind: "primary"
        icon: "edit"
        text: "Arranger sur le bureau"
        onClicked: Ui.editDesktopWidgets()
    }

    Repeater {
        model: Catalog.GROUPS

        Group {
            id: group

            required property string modelData
            required property int index

            title: modelData

            Repeater {
                model: Catalog.KINDS.filter(k => k.group === group.index)

                SettingRow {
                    id: row

                    required property var modelData
                    readonly property bool shown: Board.isOn(modelData.id)

                    minimum: 46
                    icon: modelData.icon
                    title: modelData.name
                    detail: modelData.internet ? "Utilise Internet : seul le nom de la ville choisie est envoyé." : ""

                    IconButton {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: row.shown
                        size: 28
                        icon: "sliders"
                        tip: "Options"
                        onClicked: {
                            options.index = Board.indexOf(row.modelData.id);
                            sheet.title = row.modelData.name;
                            sheet.show();
                        }
                    }

                    Toggle {
                        anchors.verticalCenter: parent.verticalCenter
                        label: row.title
                        checked: row.shown
                        onToggled: on => Board.setEnabled(row.modelData.id, on, null)
                    }
                }
            }
        }
    }

    Sheet {
        id: sheet

        sheetWidth: 400
        actions: Btn {
            kind: "primary"
            text: "Terminé"
            onClicked: sheet.close()
        }

        WidgetOptions {
            id: options

            width: parent.width
            index: -1
        }
    }
}
