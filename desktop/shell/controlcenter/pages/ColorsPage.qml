pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    // The first one is the accent of the neutral palette.
    readonly property var swatches: Theme.dark ? ["#d8d8d8", "#ffffff", "#9a9aa2", "#b9c4d6", "#a9c1b4", "#d3c3a6", "#cdb0ad", "#b9b2d0"] : ["#2b2b30", "#000000", "#5a5a62", "#3d5274", "#3b5f4c", "#6b5626", "#7a3f3a", "#564a80"]
    readonly property bool busy: Cli.isBusy("theme")
    readonly property string accent: Theme.hex(Theme.accent)
    // What the user changed compared with the profile: {"scheme", "palette", "accent"}.
    property var chosen: ({})
    readonly property bool tinted: Theme.source !== "mono" || Boolean(chosen.accent)

    title: "Couleurs"
    detail: "La palette s'applique au bureau, aux terminaux et aux applications GTK et Qt. Le contraste des textes est toujours vérifié."

    function theme(args: var): void {
        Cli.noctis(["theme", ...args], refresh, { key: "theme", title: "Couleurs non appliquées" });
    }

    function refresh(): void {
        Cli.noctis(["theme", "show"], result => {
            if (result.ok)
                root.chosen = result.data.chosen || {};
        }, { silent: true });
    }

    Component.onCompleted: refresh()

    Group {
        title: "Apparence"

        ChoiceRow {
            title: "Mode"
            enabled: !root.busy
            options: [{ id: "dark", name: "Sombre", icon: "moon" }, { id: "light", name: "Clair", icon: "sun" }]
            value: Theme.scheme
            onChosen: id => root.theme(["set-scheme", id])
        }

        SettingRow {
            title: "Couleurs du fond d'écran"
            detail: Theme.source === "mono" ? "Palette neutre : noir, blanc et gris." : "La palette actuelle est calculée à partir du fond d'écran."

            Btn {
                visible: root.tinted
                kind: "ghost"
                text: "Palette neutre"
                enabled: !root.busy
                onClicked: root.theme(["set-palette", "mono"])
            }

            Btn {
                icon: "palette"
                text: "Calculer depuis le fond"
                busy: root.busy
                onClicked: root.theme(["from-wallpaper"])
            }
        }
    }

    Group {
        title: "Couleur d'accent"
        inset: 16

        Column {
            width: parent.width
            spacing: 16

            Row {
                spacing: 12

                Repeater {
                    model: root.swatches

                    Rectangle {
                        id: swatch

                        required property string modelData
                        readonly property bool current: modelData === root.accent

                        width: 38
                        height: 38
                        radius: 19
                        color: modelData
                        border.width: swatch.activeFocus ? 2 : 1
                        border.color: swatch.activeFocus ? Theme.fg : Theme.lineStrong
                        activeFocusOnTab: true
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: "Accent " + modelData
                        Accessible.checked: current
                        Accessible.onPressAction: swatch.choose()
                        Keys.onReturnPressed: swatch.choose()
                        Keys.onSpacePressed: swatch.choose()

                        function choose(): void {
                            if (!root.busy)
                                root.theme(["set-accent", swatch.modelData]);
                        }

                        Rectangle {
                            anchors.centerIn: parent
                            visible: swatch.current
                            width: 46
                            height: 46
                            radius: 23
                            color: "transparent"
                            border.width: 2
                            border.color: Theme.fg
                        }

                        MouseArea {
                            anchors.fill: parent
                            enabled: !root.busy
                            cursorShape: Qt.PointingHandCursor
                            onClicked: swatch.choose()
                        }
                    }
                }
            }

            Row {
                spacing: 10

                Rectangle {
                    width: 34
                    height: 34
                    radius: Theme.radius
                    color: hexField.valid ? hexField.text : Theme.accent
                    border.width: 1
                    border.color: Theme.line
                }

                Field {
                    id: hexField

                    readonly property bool valid: /^#[0-9a-fA-F]{6}$/.test(text)

                    width: 130
                    placeholder: root.accent
                    invalid: text !== "" && !valid
                    onAccepted: {
                        if (valid)
                            root.theme(["set-accent", text.toLowerCase()]);
                    }
                }

                Btn {
                    text: "Appliquer"
                    enabled: hexField.valid && !root.busy
                    onClicked: root.theme(["set-accent", hexField.text.toLowerCase()])
                }
            }

            Txt {
                width: parent.width
                wrapMode: Text.Wrap
                kind: "caption"
                text: "Une couleur trop proche du fond est ajustée automatiquement pour rester lisible."
            }
        }
    }

    Group {
        title: "Palette active"
        inset: 16

        Grid {
            id: tokens

            width: parent.width
            columns: 5
            spacing: 10

            Repeater {
                model: [
                    { name: "Fond", c: Theme.bg }, { name: "Fond secondaire", c: Theme.bgAlt }, { name: "Surface", c: Theme.surface }, { name: "Surface haute", c: Theme.surfaceAlt }, { name: "Bordure", c: Theme.border },
                    { name: "Texte", c: Theme.fg }, { name: "Texte secondaire", c: Theme.fgDim }, { name: "Discret", c: Theme.muted }, { name: "Accent", c: Theme.accent }, { name: "Sur l'accent", c: Theme.accentFg },
                    { name: "Danger", c: Theme.danger }, { name: "Attention", c: Theme.warning }, { name: "Correct", c: Theme.ok }
                ]

                Column {
                    id: token

                    required property var modelData

                    width: (tokens.width - tokens.spacing * 4) / 5
                    spacing: 5

                    Rectangle {
                        width: parent.width
                        height: 40
                        radius: Theme.radius
                        color: token.modelData.c
                        border.width: 1
                        border.color: Theme.lineStrong
                    }

                    Txt {
                        width: parent.width
                        size: 11
                        text: token.modelData.name
                    }

                    Txt {
                        width: parent.width
                        kind: "mono"
                        size: 10
                        color: Theme.fgDim
                        text: Theme.hex(token.modelData.c)
                    }
                }
            }
        }
    }
}
