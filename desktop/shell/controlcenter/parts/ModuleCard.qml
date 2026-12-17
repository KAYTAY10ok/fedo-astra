pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components

// One optional module: what it is, where it comes from, who vouches for it, and its action.
Rectangle {
    id: root

    required property var module
    property bool expanded: false
    readonly property bool active: ModuleJobs.current === module.id
    readonly property bool queued: ModuleJobs.isQueued(module.id)
    readonly property string failure: ModuleJobs.failures[module.id] || ""
    readonly property var review: [
        { label: "Source", value: module.source || "Non précisée" },
        { label: "Clé ou empreinte de confiance", value: module.anchor || "Aucune empreinte déclarée" },
        { label: "Éditeur", value: module.unofficial ? "Ce paquet Flathub n'est pas publié par l'auteur du logiciel." : "" },
        { label: "Paquets", value: module.packages.join(", ") },
        { label: "Téléchargement", value: String(module.size) },
        { label: "Risque", value: module.risk }
    ].filter(f => f.value !== "")

    height: body.height + 28
    radius: Theme.radiusCard
    color: Theme.card
    border.width: 1
    border.color: active ? Theme.fgDim : Theme.line

    component Fact: Row {
        id: fact

        property string label: ""
        property string value: ""

        visible: value !== ""
        width: body.width
        spacing: 12

        Txt {
            width: 150
            wrapMode: Text.Wrap
            kind: "caption"
            color: Theme.muted
            text: fact.label
        }

        Txt {
            width: fact.width - 162
            wrapMode: Text.Wrap
            size: 11
            lineHeight: 1.15
            text: fact.value
        }
    }

    Connections {
        target: ModuleJobs

        function onFinished(id: string): void {
            if (id === root.module.id)
                root.expanded = true;
        }
    }

    Column {
        id: body

        x: 16
        y: 14
        width: parent.width - 32
        spacing: 10

        Item {
            width: parent.width
            height: Math.max(heading.height, action.height)

            Column {
                id: heading

                width: parent.width - action.width - 20
                spacing: 4

                Row {
                    width: parent.width
                    spacing: 8

                    Txt {
                        width: Math.min(implicitWidth, parent.width - 90)
                        font.weight: Font.DemiBold
                        text: root.module.name
                    }

                    Txt {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: root.module.installed
                        kind: "caption"
                        color: Theme.ok
                        text: "Installé"
                    }
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    wrapMode: Text.Wrap
                    kind: "caption"
                    lineHeight: 1.15
                    text: root.module.description
                }

                Row {
                    spacing: 12

                    Txt {
                        visible: text !== ""
                        kind: "caption"
                        color: Theme.muted
                        text: String(root.module.size)
                    }

                    Txt {
                        kind: "caption"
                        color: link.containsMouse ? Theme.fg : Theme.fgDim
                        font.underline: true
                        text: root.expanded ? "Masquer les détails" : root.module.installable ? "Source, confiance et risque" : "Voir la marche à suivre"

                        MouseArea {
                            id: link

                            anchors.fill: parent
                            anchors.margins: -4
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.expanded = !root.expanded
                        }
                    }
                }
            }

            Btn {
                id: action

                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: root.module.installable
                icon: root.module.installed || root.queued || root.active ? "" : "download"
                busy: root.active
                text: root.active ? (ModuleJobs.verb === "install" ? "Installation" : "Suppression") : root.queued ? "Annuler" : root.module.installed ? "Supprimer" : "Installer"
                onClicked: {
                    if (root.queued)
                        ModuleJobs.forget(root.module.id);
                    else if (root.module.installed)
                        ModuleJobs.start("remove", root.module.id);
                    else
                        consent.show();
                }
            }
        }

        Txt {
            visible: root.active || root.queued
            width: parent.width
            elide: Text.ElideMiddle
            kind: "mono"
            size: 11
            color: Theme.fgDim
            text: root.queued ? "En attente de la fin de l'action en cours" : ModuleJobs.step
        }

        Banner {
            visible: root.failure !== "" && !root.active && !root.queued
            width: parent.width
            kind: "danger"
            text: root.failure
        }

        Column {
            id: facts

            visible: root.expanded
            width: parent.width
            spacing: 6

            Repeater {
                model: root.module.installable ? root.review : root.review.filter(f => f.label === "Risque")

                Fact {
                    required property var modelData

                    label: modelData.label
                    value: modelData.value
                }
            }

            Repeater {
                model: root.module.steps

                Fact {
                    required property string modelData
                    required property int index

                    label: index === 0 ? "À faire vous-même" : ""
                    value: modelData
                }
            }

            Btn {
                visible: root.module.homepage !== ""
                size: 26
                kind: "ghost"
                icon: "external"
                text: root.module.homepage.replace(/^https?:\/\//, "").replace(/\/$/, "")
                onClicked: Quickshell.execDetached(["xdg-open", root.module.homepage])
            }
        }
    }

    // Shown before anything is enabled, as required for third-party sources.
    Sheet {
        id: consent

        title: "Installer « " + root.module.name + " » ?"
        detail: root.module.description
        sheetWidth: 520

        actions: [
            Btn {
                kind: "ghost"
                text: "Annuler"
                onClicked: consent.close()
            },
            Btn {
                kind: "primary"
                text: "Installer"
                onClicked: {
                    consent.close();
                    ModuleJobs.start("install", root.module.id);
                }
            }
        ]

        Column {
            width: parent.width
            spacing: 10

            Repeater {
                model: root.review

                Column {
                    id: line

                    required property var modelData

                    width: parent ? parent.width : 0
                    spacing: 3

                    Txt {
                        kind: "label"
                        text: line.modelData.label
                    }

                    Txt {
                        width: parent.width
                        wrapMode: Text.Wrap
                        size: 12
                        lineHeight: 1.15
                        text: line.modelData.value
                    }
                }
            }
        }
    }
}
