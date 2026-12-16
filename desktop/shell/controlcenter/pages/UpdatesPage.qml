pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var auto: null

    title: "Mises à jour"
    detail: "Les paquets viennent de Fedora et des sources que vous avez acceptées ; leurs signatures sont toujours vérifiées."
    Component.onCompleted: {
        Updates.status();
        readAuto();
    }

    function readAuto(): void {
        Cli.noctis(["update", "auto", "status"], result => auto = result.ok && typeof result.data.auto === "boolean" ? result.data : null, { silent: true });
    }

    actions: Btn {
        icon: "refresh"
        text: "Rechercher"
        busy: Updates.checking
        onClicked: Updates.check()
    }

    Banner {
        visible: Updates.rebootRequired
        width: parent.width
        kind: "warning"
        text: "Un redémarrage est nécessaire pour terminer la dernière mise à jour."
    }

    Group {
        SettingRow {
            icon: Updates.known && Updates.available === 0 ? "check" : "download"
            minimum: 68
            title: !Updates.known ? "État inconnu" : Updates.available === 0 ? "Le système est à jour" : Updates.available + (Updates.available > 1 ? " mises à jour disponibles" : " mise à jour disponible")
            detail: [Updates.security > 0 ? "dont " + Updates.security + " de sécurité" : "", Updates.lastCheck ? "Vérifié : " + Clock.stamp(Updates.lastCheck) : ""].filter(t => t).join(" · ")

            Btn {
                kind: "primary"
                text: Updates.applying ? "Installation…" : "Tout installer"
                visible: Updates.available > 0
                busy: Updates.applying
                onClicked: Updates.apply()
            }
        }

        SwitchRow {
            visible: root.auto !== null
            title: "Installer automatiquement les correctifs de sécurité"
            detail: root.auto && root.auto.reason ? root.auto.reason : "En arrière-plan, sans redémarrage forcé."
            enabled: root.auto !== null && root.auto.available !== false && !Cli.isBusy("update-auto")
            checked: root.auto !== null && root.auto.auto === true
            onSwitched: on => Cli.noctis(["update", "auto", on ? "on" : "off"], () => root.readAuto(), { key: "update-auto", title: "Mises à jour automatiques" })
        }
    }

    Group {
        visible: Updates.packages.length > 0
        title: "Paquets"

        Repeater {
            model: Updates.packages

            SettingRow {
                id: row

                required property var modelData

                minimum: 40
                title: modelData.name

                Txt {
                    visible: row.modelData.security
                    kind: "caption"
                    color: Theme.warning
                    text: "Sécurité"
                }

                Txt {
                    kind: "mono"
                    size: 11
                    color: Theme.fgDim
                    text: row.modelData.version
                }
            }
        }
    }
}
