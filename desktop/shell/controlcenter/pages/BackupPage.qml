pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var configs: []
    // null until an administrator has listed them
    property var snapshots: null
    property string snapshotError: ""
    property string configError: ""
    property bool loaded: false
    property bool rebootNeeded: false
    property bool showAll: false

    title: "Sauvegarde et restauration"
    detail: "Trois filets différents : vos réglages, le système, et vos fichiers sur un autre disque."
    Component.onCompleted: refresh()

    function refresh(): void {
        Cli.noctis(["backup", "list"], result => {
            loaded = true;
            configError = result.ok ? "" : result.error;
            if (!result.ok)
                return;
            configs = result.data.configs || [];
            if (Array.isArray(result.data.snapshots))
                snapshots = result.data.snapshots;
        }, { key: "backup-list", silent: true });
    }

    function listSnapshots(): void {
        Cli.noctis(["backup", "list", "--admin"], result => {
            snapshotError = result.ok ? result.data.snapshots_error || "" : result.error;
            if (result.ok && Array.isArray(result.data.snapshots))
                snapshots = result.data.snapshots;
        }, { key: "snapshot-list", silent: true });
    }

    function describe(reason: string): string {
        const known = [[/^profile apply (.+)$/, "Avant le profil « $1 »"], [/^theme\b.*$/, "Avant un changement de couleurs"], [/^wallpaper\b.*$/, "Avant un changement de fond d'écran"], [/^config reset (.+)$/, "Avant la réinitialisation de « $1 »"]];
        const hit = known.find(k => k[0].test(reason));
        return hit ? reason.replace(hit[0], hit[1]) : reason || "Sauvegarde";
    }

    Banner {
        visible: root.rebootNeeded
        width: parent.width
        kind: "warning"
        text: "Redémarrez pour démarrer sur l'instantané restauré."
    }

    Group {
        title: "Vos réglages"
        note: "Un point de retour est créé à chaque changement de profil. Les archives contiennent ~/.config/noctis et ~/.config/hypr."
        actions: Btn {
            size: 28
            icon: "plus"
            text: "Archiver maintenant"
            busy: Cli.isBusy("backup-config")
            onClicked: Cli.noctis(["backup", "config"], result => {
                if (result.ok)
                    Toasts.success("Réglages archivés", "");
                root.refresh();
            }, { key: "backup-config", title: "Archive impossible" })
        }

        Repeater {
            model: root.showAll ? root.configs : root.configs.slice(0, 5)

            SettingRow {
                id: config

                required property var modelData

                minimum: 50
                icon: modelData.kind === "archive" ? "box" : "history"
                title: root.describe(modelData.reason || "")
                detail: Clock.stamp(modelData.date)

                Btn {
                    size: 28
                    text: "Restaurer"
                    enabled: !Cli.isBusy("backup-restore")
                    onClicked: confirm.ask("Restaurer ces réglages ?", root.describe(config.modelData.reason || "") + ", " + Clock.stamp(config.modelData.date) + ". Les fenêtres ouvertes sont conservées.", "Restaurer", () => Cli.noctis(["backup", "restore-config", String(config.modelData.id)], result => {
                        if (result.ok)
                            Toasts.success("Réglages restaurés", "");
                        root.refresh();
                        Profiles.refresh();
                    }, { key: "backup-restore", title: "Restauration impossible" }))
                }
            }
        }

        SettingRow {
            visible: root.configs.length > 5
            minimum: 42
            title: root.configs.length + " sauvegardes"

            Btn {
                size: 28
                kind: "ghost"
                text: root.showAll ? "Réduire" : "Tout afficher"
                onClicked: root.showAll = !root.showAll
            }
        }

        SettingRow {
            visible: root.configs.length === 0
            title: root.configError !== "" ? "Liste indisponible" : root.loaded ? "Aucune sauvegarde pour l'instant" : "Lecture…"
            detail: root.configError
            detailColor: Theme.danger
        }
    }

    Group {
        title: "Le système"
        note: "Les instantanés Btrfs enregistrent le système, pas vos documents. Ils sont sur le même disque : ils protègent d'une mauvaise mise à jour, pas d'une panne."
        actions: [
            Btn {
                size: 28
                visible: root.snapshots === null
                icon: "unlock"
                text: "Afficher les instantanés"
                busy: Cli.isBusy("snapshot-list")
                onClicked: root.listSnapshots()
            },
            Btn {
                size: 28
                icon: "plus"
                text: "Créer"
                busy: Cli.isBusy("snapshot-create")
                onClicked: prompt.ask("Créer un instantané", "Une courte description pour le reconnaître plus tard.", "Avant modification", "Créer", text => Cli.noctis(["backup", "snapshot", text], result => {
                    if (!result.ok)
                        return;
                    Toasts.success("Instantané créé", text);
                    root.listSnapshots();
                }, { key: "snapshot-create", title: "Instantané non créé" }))
            }
        ]

        Repeater {
            model: root.snapshots || []

            SettingRow {
                id: snapshot

                required property var modelData

                minimum: 50
                icon: "layers"
                title: modelData.description || "Sans description"
                detail: "N° " + modelData.id + " · " + Clock.stamp(modelData.date)

                Btn {
                    visible: snapshot.modelData.restorable !== false
                    size: 28
                    text: "Restaurer"
                    enabled: !Cli.isBusy("snapshot-restore")
                    onClicked: confirm.ask("Revenir à cet instantané ?", "« " + snapshot.title + " », " + Clock.stamp(snapshot.modelData.date) + ". Le système reviendra à cet état au prochain démarrage ; les logiciels installés depuis seront perdus. Vos documents ne changent pas.", "Restaurer", () => Cli.noctis(["backup", "restore-snapshot", String(snapshot.modelData.id)], result => {
                        if (result.ok)
                            root.rebootNeeded = true;
                    }, { key: "snapshot-restore", title: "Restauration impossible" }))
                }
            }
        }

        SettingRow {
            visible: root.snapshots === null || root.snapshots.length === 0
            icon: "lock"
            title: root.snapshots === null ? "Réservé à l'administrateur" : "Aucun instantané"
            detail: root.snapshotError !== "" ? root.snapshotError : root.snapshots === null ? "La liste s'affiche après authentification." : ""
            detailColor: root.snapshotError !== "" ? Theme.danger : Theme.fgDim
        }
    }

    Group {
        title: "Vos fichiers"

        SettingRow {
            icon: "disk"
            title: "Sauvegarde chiffrée sur un autre disque"
            detail: "Avec restic, dans un terminal : le mot de passe n'est jamais confié à cette fenêtre. Branchez d'abord le disque."

            Btn {
                text: "Choisir le dossier"
                onClicked: folderPrompt.ask("Sauvegarder vos fichiers", "Dossier d'un disque externe. Un dépôt chiffré y est créé la première fois.", "/run/media/" + Brand.user + "/", "Ouvrir le terminal", path => Quickshell.execDetached(["kitty", "--hold", "--title", "Sauvegarde", "noctis", "backup", "external", Paths.expand(path)]))
            }
        }
    }

    ConfirmSheet {
        id: confirm
    }

    PromptSheet {
        id: prompt
    }

    PromptSheet {
        id: folderPrompt
    }
}
