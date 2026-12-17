import QtQuick
import qs.services
import qs.components
import "../../controlcenter/parts"

Step {
    Component.onCompleted: Updates.status()

    Group {
        AutoUpdateRow {}

        SettingRow {
            icon: Updates.known && Updates.available === 0 ? "check" : "download"
            minimum: 64
            title: !Updates.known ? "Aucune vérification pour l'instant" : Updates.available === 0 ? "Le système est à jour" : Updates.available + (Updates.available > 1 ? " mises à jour disponibles" : " mise à jour disponible")
            detail: Updates.lastCheck ? "Vérifié : " + Clock.stamp(Updates.lastCheck) : Net.online ? "" : "Une connexion au réseau est nécessaire."

            Btn {
                text: "Rechercher"
                icon: "refresh"
                busy: Updates.checking
                enabled: !Updates.checking && !Updates.applying
                onClicked: Updates.check()
            }

            Btn {
                visible: Updates.available > 0
                kind: "primary"
                text: Updates.applying ? "Installation…" : "Tout installer"
                busy: Updates.applying
                onClicked: Updates.apply()
            }
        }
    }

    Banner {
        visible: Updates.rebootRequired
        width: parent.width
        kind: "warning"
        text: "Un redémarrage est nécessaire pour terminer la dernière mise à jour."
    }
}
