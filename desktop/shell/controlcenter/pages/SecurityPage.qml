pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import qs.securitycenter
import "../parts"

Page {
    id: root

    property var checks: []
    property string checkError: ""
    readonly property bool checking: Cli.isBusy("doctor")
    readonly property var marks: ({
        ok: { icon: "check", color: Theme.ok },
        warn: { icon: "warning", color: Theme.warning },
        fail: { icon: "close", color: Theme.danger }
    })

    title: "Sécurité"
    detail: Security.known ? "Niveau actuel : " + Security.levelName + "." : "L'état de sécurité n'est pas encore connu."
    Component.onCompleted: Security.refresh()

    function diagnose(): void {
        Cli.noctis(["doctor"], result => {
            // doctor exits with 1 when a check fails; its report is still valid.
            const list = result.data && Array.isArray(result.data.checks) ? result.data.checks : null;
            checks = list || [];
            checkError = list ? "" : result.error || "Diagnostic indisponible";
        }, { key: "doctor", silent: true });
    }

    Column {
        width: parent.width
        spacing: 8
        visible: Security.alerts.length > 0

        Repeater {
            model: Security.alerts

            Banner {
                required property var modelData

                width: root.maxWidth > 0 && parent ? parent.width : 0
                kind: modelData.kind
                text: modelData.text
            }
        }
    }

    Group {
        title: "Niveau de protection"
        note: "Durcir est immédiat. Revenir à un niveau plus souple depuis le Verrouillage demande une authentification."
        actions: Btn {
            size: 26
            kind: "ghost"
            text: "Comparer les niveaux"
            onClicked: Ui.settingsPage = "levels"
        }

        inset: 12

        LevelChooser {
            width: parent.width
        }
    }

    Group {
        title: "Urgence"
        inset: 18

        CutControl {
            width: parent.width
        }
    }

    Group {
        title: "État"

        SettingRow {
            icon: "shield-check"
            title: "SELinux"

            Txt {
                color: Security.selinux === "enforcing" ? Theme.ok : Security.known ? Theme.danger : Theme.fgDim
                text: Security.selinux === "enforcing" ? "Actif (enforcing)" : ({ permissive: "Permissif : rien n'est bloqué", disabled: "Désactivé" })[Security.selinux] || "Inconnu"
            }
        }

        SettingRow {
            icon: "shield"
            title: "Pare-feu"

            Txt {
                color: Security.state.firewall === "running" ? Theme.ok : Security.known ? Theme.danger : Theme.fgDim
                text: Security.state.firewall === "running" ? "Actif" : Security.state.firewall === "stopped" ? "Arrêté" : Security.state.firewall || "Inconnu"
            }
        }

        SettingRow {
            icon: "key"
            title: "VPN"
            detail: Security.vpn.killswitch ? "Le trafic hors du tunnel est bloqué." : ""

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                color: Security.vpn.active ? Theme.fg : Theme.fgDim
                text: Security.vpn.active ? Security.vpn.name || "Actif" : "Inactif"
            }

            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                size: 28
                icon: "right"
                tip: "Ouvrir les réglages VPN"
                onClicked: Ui.settingsPage = "vpn"
            }
        }

        SettingRow {
            icon: "unplug"
            title: "Contrôle des périphériques USB"

            Txt {
                color: Theme.fgDim
                text: ({ on: "Actif", off: "Inactif", running: "Actif", active: "Actif" })[Security.state.usbguard] || Security.state.usbguard || "Inconnu"
            }
        }

        // Firewall, VPN and USB lines come from the helper report, rewritten on network and Noctis events only.
        SettingRow {
            id: report

            readonly property real stamp: Security.state.updated ? new Date(Security.state.updated).getTime() : NaN

            icon: "history"
            title: "Rapport du service de sécurité"
            detail: "Réécrit à chaque changement de réseau ou de niveau."

            Txt {
                color: Theme.fgDim
                text: isNaN(report.stamp) ? "Date inconnue" : Clock.ago(report.stamp)
            }
        }
    }

    Group {
        title: "Diagnostic"
        note: root.checks.length === 0 && root.checkError === "" ? "Vérifie SELinux, le pare-feu, le chiffrement du disque, Secure Boot, les services en échec et la signature des paquets installés." : ""
        actions: Btn {
            size: 28
            icon: "activity"
            text: root.checks.length > 0 ? "Relancer" : "Lancer le diagnostic"
            busy: root.checking
            onClicked: root.diagnose()
        }

        Repeater {
            model: root.checks

            SettingRow {
                id: check

                required property var modelData
                readonly property var mark: root.marks[modelData.status] || { icon: "info", color: Theme.fgDim }

                minimum: 46
                title: modelData.name || modelData.id
                detail: [modelData.message, modelData.status === "ok" ? "" : modelData.hint].filter(t => t).join("\n")

                Icon {
                    name: check.mark.icon
                    size: 18
                    color: check.mark.color
                }
            }
        }
    }

    Banner {
        visible: root.checkError !== ""
        width: parent.width
        kind: "danger"
        text: root.checkError
    }

    Group {
        title: "Connexions actives"
        inset: 16

        ConnectionList {
            width: parent.width
            limit: 14
        }
    }
}
