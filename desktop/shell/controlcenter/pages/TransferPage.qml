pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var report: null
    property string part: "theme"
    readonly property var parts: [
        { id: "theme", name: "Couleurs", detail: "mode, accent, polices et icônes" },
        { id: "wallpaper", name: "Fond d'écran", detail: "image, diaporama et pause" },
        { id: "shell", name: "Session", detail: "préréglage de fenêtres et lancements" },
        { id: "hypr", name: "Hyprland", detail: "point d'entrée, verrouillage et veille ; user.lua est conservé" },
        { id: "kitty", name: "Terminal", detail: "~/.config/kitty" },
        { id: "all", name: "Tout", detail: "toute la configuration de Noctis, profil compris" }
    ]
    readonly property var chosen: parts.find(p => p.id === part)

    title: "Importer et exporter"
    detail: "Un fichier .noctisprofile contient un profil complet. Il se relit sur une autre machine et ne contient ni mot de passe ni donnée personnelle."
    Component.onCompleted: Profiles.refresh()

    Group {
        title: "Profils"

        SettingRow {
            icon: "upload"
            title: "Exporter le profil actif"
            detail: ShellState.profileName

            Btn {
                text: "Exporter"
                busy: Cli.isBusy("profile-export")
                onClicked: picker.save("Exporter « " + ShellState.profileName + " »", Profiles.current + ".noctisprofile", path => Cli.noctis(["profile", "export", Profiles.current, path], result => {
                    if (result.ok)
                        Toasts.success("Profil exporté", Paths.pretty(result.data.path || path));
                }, { key: "profile-export", title: "Export impossible" }))
            }
        }

        SettingRow {
            icon: "download"
            title: "Importer un profil"
            detail: "Le fichier est vérifié ; les commandes qu'il voudrait lancer sont retirées."

            Btn {
                text: "Importer"
                busy: Cli.isBusy("profile-import")
                onClicked: picker.pick("Importer un profil", ["noctisprofile", "json"], path => Cli.noctis(["profile", "import", path], result => {
                    if (!result.ok)
                        return;
                    const warnings = result.data.warnings || [];
                    Toasts.push(warnings.length > 0 ? "info" : "success", "Profil importé", warnings.join("\n") || result.data.id || "");
                    Profiles.refresh();
                }, { key: "profile-import", title: "Import refusé" }))
            }
        }
    }

    Group {
        title: "Vérification"

        SettingRow {
            icon: "check"
            title: "Vérifier la configuration"
            detail: root.report === null ? "Relit le profil, les fichiers générés et user.lua sans rien changer." : root.report.valid ? "Aucune erreur." + (root.report.hyprland_checked === false ? " Hyprland n'a pas pu contrôler ses fichiers." : "") : root.report.errors.join("\n")
            detailColor: root.report === null ? Theme.fgDim : root.report.valid ? Theme.ok : Theme.danger

            Btn {
                text: "Vérifier"
                busy: Cli.isBusy("config-validate")
                onClicked: Cli.noctis(["config", "validate"], result => {
                    // An invalid configuration is a valid answer of this command.
                    if (result.data && Array.isArray(result.data.errors))
                        root.report = result.data;
                    else
                        Toasts.error("Vérification impossible", result.error);
                }, { key: "config-validate", silent: true })
            }
        }
    }

    Group {
        title: "Réinitialiser"
        note: "La configuration actuelle est archivée avant chaque réinitialisation : voyez « Sauvegarde et restauration »."
        inset: 16
        spacingInside: 14

        Flow {
            width: parent.width
            spacing: 6

            Repeater {
                model: root.parts

                Btn {
                    required property var modelData

                    size: 30
                    kind: root.part === modelData.id ? "primary" : "normal"
                    text: modelData.name
                    onClicked: root.part = modelData.id
                }
            }
        }

        Item {
            width: parent.width
            height: 34

            Txt {
                anchors.left: parent.left
                anchors.right: reset.left
                anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                kind: "caption"
                text: "Concerne : " + root.chosen.detail + "."
            }

            Btn {
                id: reset

                anchors.right: parent.right
                kind: "danger"
                icon: "rollback"
                text: "Réinitialiser"
                busy: Cli.isBusy("config-reset")
                onClicked: confirm.ask("Réinitialiser « " + root.chosen.name + " » ?", "Les réglages d'origine reviennent pour : " + root.chosen.detail + ". Une archive de l'état actuel est créée.", "Réinitialiser", () => Cli.noctis(["config", "reset", root.part], result => {
                    if (!result.ok)
                        return;
                    const warnings = result.data.warnings || [];
                    Toasts.push(warnings.length > 0 ? "info" : "success", "Réglages d'origine rétablis", warnings.join("\n"));
                    Profiles.refresh();
                }, { key: "config-reset", title: "Réinitialisation impossible" }))
            }
        }
    }

    ConfirmSheet {
        id: confirm
    }

    FilePicker {
        id: picker
    }
}
