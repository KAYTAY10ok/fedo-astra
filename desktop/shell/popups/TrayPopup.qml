pragma ComponentBehavior: Bound
import QtQml
import QtQuick
import Quickshell
import qs.services
import qs.components

// Context menu of a tray item, drawn with the shell's own components. Submenus replace the page.
PopupSurface {
    id: root

    readonly property var item: Ui.trayItem
    property var trail: []

    onItemChanged: trail = item ? [item.menu] : []
    Component.onCompleted: trail = item ? [item.menu] : []

    name: "tray"
    cardWidth: 250
    padding: 6

    // An application drops the content of a menu nobody holds open: keep the parents of the
    // submenu on display.
    Instantiator {
        model: ScriptModel {
            values: root.trail
        }
        delegate: QsMenuOpener {
            required property var modelData

            menu: modelData
        }
    }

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
                            visible: line.modelData.hasChildren || line.modelData.checkState === Qt.Checked
                            anchors.verticalCenter: parent.verticalCenter
                            name: line.modelData.hasChildren ? "right" : "check"
                            size: 14
                        }
                    }
                }
            }
        }
    }
}
