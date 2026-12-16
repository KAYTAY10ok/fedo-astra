pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import qs.popups
import "../parts"

Page {
    id: root

    property string armed: ""

    title: "Énergie"
    detail: Battery.present ? "Batterie, mode d'alimentation et session." : "Cette machine n'a pas de batterie."

    Group {
        visible: Battery.present
        title: "Batterie"
        inset: 18

        Column {
            width: parent.width
            spacing: 12

            Item {
                width: parent.width
                height: 34

                Txt {
                    id: level

                    size: 28
                    font.weight: Font.Light
                    text: Units.percent(Battery.level)
                }

                Txt {
                    anchors.right: parent.right
                    anchors.verticalCenter: level.verticalCenter
                    kind: "dim"
                    text: [Battery.statusText, Battery.watts > 0.1 ? Battery.watts.toFixed(1).replace(".", ",") + " W" : ""].filter(t => t).join(" · ")
                }
            }

            Meter {
                width: parent.width
                implicitHeight: 8
                value: Battery.level
                fill: Battery.low ? Theme.danger : Theme.accent
            }

            Txt {
                visible: Battery.present && Battery.device.healthSupported
                kind: "caption"
                text: visible ? "Capacité restante par rapport à l'origine : " + Math.round(Battery.device.healthPercentage) + " %" : ""
            }
        }
    }

    Group {
        inset: 18

        PowerProfileChooser {
            width: parent.width
        }
    }

    Group {
        title: "Session"
        note: "L'extinction de l'écran et la veille automatiques se règlent dans ~/.config/hypr/hypridle.conf, lu au début de la session."
        actions: Btn {
            size: 26
            kind: "ghost"
            icon: "edit"
            text: "Délais de veille"
            onClicked: Apps.edit(Paths.configRoot + "/hypr/hypridle.conf")
        }

        Repeater {
            model: Session.actions

            SettingRow {
                id: action

                required property var modelData
                readonly property bool asking: root.armed === modelData.id

                minimum: 48
                icon: modelData.icon
                title: modelData.label
                detail: asking ? "Les travaux non enregistrés seront perdus." : ""

                Btn {
                    visible: action.asking
                    kind: "ghost"
                    size: 30
                    text: "Annuler"
                    onClicked: root.armed = ""
                }

                Btn {
                    kind: action.asking ? "danger" : "normal"
                    size: 30
                    text: action.asking ? "Confirmer" : action.modelData.label
                    onClicked: {
                        if (action.modelData.confirm && !action.asking) {
                            root.armed = action.modelData.id;
                            return;
                        }
                        root.armed = "";
                        Session.run(action.modelData.id);
                    }
                }
            }
        }
    }
}
