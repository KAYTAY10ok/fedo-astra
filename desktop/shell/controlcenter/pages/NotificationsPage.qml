import QtQuick
import Quickshell
import qs.services
import qs.components
import "../parts"

Page {
    title: "Notifications"
    detail: "Les notifications urgentes s'affichent toujours, même en mode Ne pas déranger."

    actions: Btn {
        icon: "bell"
        text: "Envoyer un essai"
        onClicked: Quickshell.execDetached(["notify-send", "--app-name=" + Brand.name, "Notification d'essai", "Voici à quoi ressemblent vos notifications."])
    }

    Group {
        SwitchRow {
            icon: "bell-off"
            title: "Ne pas déranger"
            detail: "Les notifications rejoignent l'historique sans s'afficher."
            checked: Notifs.dnd
            onSwitched: on => Notifs.setDnd(on)
        }
    }

    Group {
        title: "Affichage"

        ChoiceRow {
            title: "Position"
            options: [{ id: "left", name: "À gauche" }, { id: "right", name: "À droite" }]
            value: Prefs.get("notificationSide")
            onChosen: id => Prefs.set("notificationSide", id)
        }

        SettingRow {
            title: "Durée d'affichage"

            Slide {
                id: seconds

                anchors.verticalCenter: parent.verticalCenter
                width: 220
                label: "Durée d'affichage"
                from: 2
                to: 20
                step: 1
                value: Prefs.get("notificationSeconds")
                onCommitted: v => Prefs.set("notificationSeconds", v)
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                width: 44
                horizontalAlignment: Text.AlignRight
                kind: "mono"
                text: Math.round(seconds.shown) + " s"
            }
        }
    }

    Group {
        title: "Historique"

        SettingRow {
            title: Notifs.items.length === 0 ? "Aucune notification" : Notifs.items.length + (Notifs.items.length > 1 ? " notifications conservées" : " notification conservée")
            detail: "L'historique reste sur cette machine et se limite aux " + Notifs.limit + " dernières."

            Btn {
                text: "Tout effacer"
                enabled: Notifs.items.length > 0
                onClicked: Notifs.clear()
            }
        }
    }
}
