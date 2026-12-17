import QtQuick
import qs.services
import qs.components

// Display name of the system (branding.conf), changed by the helper after authentication.
SettingRow {
    id: root

    minimum: 64
    title: "Nom du système"
    detail: "Repris au démarrage, à la connexion et sur l'écran de verrouillage."

    Field {
        id: field

        anchors.verticalCenter: parent.verticalCenter
        width: 200
        text: Brand.name
        input.maximumLength: 40
        onAccepted: save.clicked()
    }

    Btn {
        id: save

        anchors.verticalCenter: parent.verticalCenter
        text: "Renommer"
        busy: Cli.isBusy("brand")
        enabled: field.text.trim() !== "" && field.text.trim() !== Brand.name && !busy
        onClicked: {
            if (enabled)
                Cli.noctis(["brand", "set-name", field.text.trim()], result => {
                    if (result.ok)
                        Toasts.success("Nom enregistré", field.text.trim());
                }, { key: "brand", title: "Nom non modifié" });
        }
    }
}
