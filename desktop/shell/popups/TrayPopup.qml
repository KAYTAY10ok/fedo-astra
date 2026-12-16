pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components

// Context menu of a tray item, drawn with the shell's own components. Submenus replace the page.
PopupSurface {
    id: root

    property var trail: Ui.trayItem ? [Ui.trayItem.menu] : []

    name: "tray"
    cardWidth: 250
    padding: 6

    QsMenuOpener {
        id: opener

        menu: root.trail.length > 0 ? root.trail[root.trail.length - 1] : null
    }

    Column {
        width: parent.width

        ListRow {
            width: parent.width
            implicitHeight: 32
            visible: root.trail.length > 1
            icon: "left"
            title: "Retour"
            onClicked: root.trail = root.trail.slice(0, -1)
        }

        Repeater {
            model: opener.children

            Loader {
                id: line

                required property var modelData

                width: parent.width
                sourceComponent: modelData.isSeparator ? separator : action

                Component {
                    id: separator

                    Item {
                        implicitHeight: 9

                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            x: 8
                            width: parent.width - 16
                            height: 1
                            color: Theme.line
                        }
                    }
                }

                Component {
                    id: action

                    ListRow {
                        implicitHeight: 32
                        enabled: line.modelData.enabled
                        opacity: enabled ? 1 : 0.4
                        icon: line.modelData.checkState === Qt.Checked ? "check" : ""
                        title: line.modelData.text.replace(/_(?=\S)/, "")
                        onClicked: {
                            if (line.modelData.hasChildren) {
                                root.trail = [...root.trail, line.modelData];
                            } else {
                                line.modelData.triggered();
                                Ui.close();
                            }
                        }

                        Icon {
                            visible: line.modelData.hasChildren
                            anchors.verticalCenter: parent.verticalCenter
                            name: "right"
                            size: 14
                        }
                    }
                }
            }
        }
    }
}
