pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    title: "Profils de sécurité"
    detail: "Ce que chaque niveau change, et ce qu'il ne garantit pas. Le niveau est commun à toute la machine et indépendant du profil graphique."
    Component.onCompleted: {
        Security.loadLevels();
        for (const id of ["daily", "secure-network", "lockdown"])
            Files.readJson(Paths.share + "/profiles/security/" + id + ".json", doc => {
                if (doc)
                    docs = Object.assign({}, docs, { [id]: doc });
            });
    }

    property var docs: ({})

    Repeater {
        model: Security.levels

        Rectangle {
            id: level

            required property var modelData
            readonly property bool current: Security.known && modelData.id === Security.level
            readonly property var doc: root.docs[modelData.id] || null
            readonly property var lines: doc && Array.isArray(doc.details) ? doc.details : []
            readonly property var limits: doc && Array.isArray(doc.limits) ? doc.limits : []

            width: parent ? parent.width : 0
            height: body.height + 36
            radius: Theme.radiusCard
            color: current ? Theme.cardHover : Theme.card
            border.width: 1
            border.color: current ? Theme.fgDim : Theme.line

            Column {
                id: body

                x: 20
                y: 18
                width: parent.width - 40
                spacing: 12

                Item {
                    width: parent.width
                    height: 34

                    Icon {
                        id: badge

                        anchors.verticalCenter: parent.verticalCenter
                        name: ({ "daily": "shield", "secure-network": "shield-check", "lockdown": "shield-lock" })[level.modelData.id] || "shield"
                        size: 24
                    }

                    Txt {
                        anchors.left: badge.right
                        anchors.leftMargin: 12
                        anchors.verticalCenter: parent.verticalCenter
                        kind: "heading"
                        text: level.modelData.name
                    }

                    Btn {
                        anchors.right: parent.right
                        text: level.current ? "Actif" : "Activer"
                        enabled: !level.current && !Cli.isBusy("security")
                        onClicked: Security.setLevel(level.modelData.id)
                    }
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    wrapMode: Text.Wrap
                    kind: "dim"
                    lineHeight: 1.15
                    text: level.modelData.description
                }

                Column {
                    width: parent.width
                    spacing: 7

                    Repeater {
                        model: [...level.lines.map(t => ({ text: t, limit: false })), ...level.limits.map(t => ({ text: t, limit: true }))]

                        Row {
                            id: line

                            required property var modelData

                            width: body.width
                            spacing: 10

                            Icon {
                                name: line.modelData.limit ? "info" : "check"
                                size: 15
                                color: line.modelData.limit ? Theme.warning : Theme.ok
                            }

                            Txt {
                                width: body.width - 26
                                wrapMode: Text.Wrap
                                size: 12
                                lineHeight: 1.15
                                color: line.modelData.limit ? Theme.fgDim : Theme.fg
                                text: line.modelData.text
                            }
                        }
                    }
                }
            }
        }
    }
}
