import QtQuick
import qs.services
import qs.components

BarPill {
    id: root

    name: "Système"
    gap: 0
    sidePadding: capsule ? 4 : 2

    BarIcon {
        icon: Notifs.dnd ? "bell-off" : "bell"
        tip: Notifs.dnd ? "Ne pas déranger" : Notifs.unread > 0 ? Notifs.unread + " notification(s) non lue(s)" : "Notifications"
        popup: "notifications"
        badge: Notifs.dnd ? 0 : Notifs.unread
        onSecondaryClicked: Notifs.setDnd(!Notifs.dnd)
    }

    BarIcon {
        icon: "sliders"
        tip: "Centre de contrôle"
        popup: "quick"
        onSecondaryClicked: Ui.openSettings("")
    }

    BarIcon {
        icon: "power"
        tip: "Session"
        onClicked: Ui.toggle("power", screen, -1)
    }
}
