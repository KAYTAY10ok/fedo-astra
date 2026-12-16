pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property int revision: 0
    readonly property int columns: width > 900 ? 3 : 2

    title: "Profils"
    detail: "Un profil réunit la disposition, les effets, la barre, le dock, les widgets, le fond d'écran et les couleurs. Il ne change jamais la sécurité."
    maxWidth: 1000
    Component.onCompleted: Profiles.refresh()

    actions: [
        Btn {
            icon: "rollback"
            text: "Revenir en arrière"
            busy: Cli.isBusy("profile-rollback")
            onClicked: Cli.noctis(["profile", "rollback"], result => {
                if (result.ok)
                    Toasts.success("État précédent rétabli", "");
                Profiles.refresh();
            }, { key: "profile-rollback", title: "Retour en arrière impossible" })
        },
        Btn {
            icon: "download"
            text: "Importer"
            busy: Cli.isBusy("profile-import")
            onClicked: picker.pick("Importer un profil", ["noctisprofile", "json"], path => Cli.noctis(["profile", "import", path], result => {
                if (!result.ok)
                    return;
                const warnings = result.data.warnings || [];
                if (warnings.length > 0)
                    Toasts.info("Profil importé", warnings.join("\n"));
                else
                    Toasts.success("Profil importé", result.data.id || "");
                Profiles.refresh();
            }, { key: "profile-import", title: "Import refusé" }))
        }
    ]

    Banner {
        visible: Profiles.error !== ""
        width: parent.width
        kind: "danger"
        text: Profiles.error
    }

    Grid {
        id: grid

        width: parent.width
        columns: root.columns
        spacing: 16

        Repeater {
            model: Profiles.list

            Rectangle {
                id: tile

                required property var modelData
                readonly property bool active: modelData.id === Profiles.current
                readonly property bool busy: Cli.isBusy("profile-" + modelData.id)

                width: (grid.width - grid.spacing * (grid.columns - 1)) / grid.columns
                height: picture.height + info.height + tools.height + 34
                radius: Theme.radiusCard
                color: active ? Theme.cardHover : Theme.card
                border.width: 1
                border.color: active ? Theme.fgDim : Theme.line

                ProfilePreview {
                    id: picture

                    x: 10
                    y: 10
                    width: parent.width - 20
                    height: Math.round(width * 9 / 16)
                    profileId: tile.modelData.id
                    revision: root.revision
                }

                MouseArea {
                    id: area

                    anchors.fill: picture
                    enabled: !tile.active && !tile.busy
                    hoverEnabled: true
                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: Profiles.apply(tile.modelData.id, null)

                    Rectangle {
                        anchors.fill: parent
                        radius: Theme.radius
                        color: Theme.scrim
                        visible: area.containsMouse || tile.busy

                        Row {
                            anchors.centerIn: parent
                            spacing: 8

                            Spinner {
                                anchors.verticalCenter: parent.verticalCenter
                                visible: tile.busy
                                size: 16
                            }

                            Txt {
                                font.weight: Font.DemiBold
                                text: tile.busy ? "Application…" : "Appliquer"
                            }
                        }
                    }
                }

                Column {
                    id: info

                    x: 14
                    anchors.top: picture.bottom
                    anchors.topMargin: 12
                    width: parent.width - 28
                    spacing: 4

                    Row {
                        width: parent.width
                        spacing: 8

                        Txt {
                            width: Math.min(implicitWidth, parent.width - (mark.visible ? 24 : 0))
                            font.weight: Font.DemiBold
                            text: tile.modelData.name
                        }

                        Icon {
                            id: mark

                            anchors.verticalCenter: parent.verticalCenter
                            visible: tile.active
                            name: "check"
                            size: 15
                        }
                    }

                    Txt {
                        width: parent.width
                        height: 28
                        verticalAlignment: Text.AlignTop
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        kind: "caption"
                        lineHeight: 1.1
                        text: tile.modelData.description || (tile.modelData.builtin ? "" : "Profil personnel")
                    }
                }

                Row {
                    id: tools

                    x: 8
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 8
                    spacing: 2

                    IconButton {
                        size: 30
                        icon: "sliders"
                        tip: tile.active ? "Personnaliser" : "Appliquer et personnaliser"
                        onClicked: {
                            if (tile.active)
                                Ui.settingsPage = "layout";
                            else
                                Profiles.apply(tile.modelData.id, result => {
                                    if (result.ok)
                                        Ui.settingsPage = "layout";
                                });
                        }
                    }

                    IconButton {
                        size: 30
                        icon: "copy"
                        tip: "Dupliquer"
                        onClicked: prompt.ask("Dupliquer « " + tile.modelData.name + " »", "La copie devient un profil personnel, modifiable librement.", tile.modelData.name + " (copie)", "Dupliquer", name => root.duplicate(tile.modelData.id, name))
                    }

                    IconButton {
                        visible: !tile.modelData.builtin
                        size: 30
                        icon: "edit"
                        tip: "Renommer"
                        onClicked: prompt.ask("Renommer le profil", "", tile.modelData.name, "Renommer", name => Editor.rename(tile.modelData.id, name, () => Profiles.refresh()))
                    }

                    IconButton {
                        visible: !tile.modelData.builtin
                        size: 30
                        icon: "terminal"
                        tip: "Ouvrir le fichier dans l'éditeur"
                        onClicked: Apps.edit(Editor.userFile(tile.modelData.id))
                    }

                    IconButton {
                        size: 30
                        icon: "upload"
                        tip: "Exporter"
                        onClicked: picker.save("Exporter « " + tile.modelData.name + " »", tile.modelData.id + ".noctisprofile", path => Cli.noctis(["profile", "export", tile.modelData.id, path], result => {
                            if (result.ok)
                                Toasts.success("Profil exporté", Paths.pretty(result.data.path || path));
                        }, { title: "Export impossible" }))
                    }

                    IconButton {
                        visible: !tile.modelData.builtin
                        size: 30
                        icon: "trash"
                        tip: tile.active ? "Un profil actif ne peut pas être supprimé" : "Supprimer"
                        enabled: !tile.active
                        onClicked: confirm.ask("Supprimer « " + tile.modelData.name + " » ?", "Le fichier du profil est effacé. Exportez-le d'abord si vous voulez le garder.", "Supprimer", () => Cli.noctis(["profile", "delete", tile.modelData.id], () => Profiles.refresh(), { title: "Suppression impossible" }))
                    }
                }
            }
        }
    }

    Txt {
        visible: Profiles.list.length === 0 && Profiles.loading
        kind: "dim"
        text: "Lecture des profils…"
    }

    Txt {
        width: parent.width
        wrapMode: Text.Wrap
        kind: "caption"
        lineHeight: 1.15
        text: "Les profils intégrés ne sont jamais modifiés : votre premier réglage crée automatiquement une copie personnelle du profil actif."
    }

    function duplicate(source: string, name: string): void {
        let id = Editor.slug(name);
        const base = id;
        for (let n = 2; Profiles.list.some(p => p.id === id); n++)
            id = base + "-" + n;
        Cli.noctis(["profile", "new", id, "--from", source], result => {
            if (result.ok)
                Editor.rename(id, name, () => Profiles.refresh());
        }, { title: "Duplication impossible" });
    }

    FilePicker {
        id: picker
    }

    PromptSheet {
        id: prompt

        placeholder: "Nom du profil"
    }

    ConfirmSheet {
        id: confirm
    }
}
