pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    title: "Mises à jour"
    detail: "Les paquets viennent de Fedora et des sources que vous avez acceptées ; leurs signatures sont toujours vérifiées."
    Component.onCompleted: Updates.status()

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

        AutoUpdateRow {}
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
