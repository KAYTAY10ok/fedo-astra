import QtQuick
import qs.services
import qs.components

StatusTile {
    id: root

    // `update status` only reads the result of the last check: after a few days it proves nothing.
    readonly property real checked: Updates.lastCheck ? new Date(Updates.lastCheck).getTime() : NaN
    readonly property bool stale: Updates.known && (isNaN(checked) || Clock.now.getTime() - checked > 3 * 86400000)

    symbol: Updates.known && Updates.available === 0 && !stale ? "check" : "download"
    name: Updates.security > 0 ? "Mises à jour · " + Updates.security + " de sécurité" : "Mises à jour"
    status: !Updates.known ? "État inconnu" : Updates.rebootRequired ? "Redémarrage requis" : Updates.available > 0 ? Updates.available + (Updates.available > 1 ? " disponibles" : " disponible") : stale ? "Vérification ancienne" + (isNaN(checked) ? "" : " (" + Clock.ago(checked) + ")") : "Système à jour"
    tone: Updates.security > 0 || Updates.rebootRequired || stale ? Theme.warning : Theme.fg
    clickable: true
    onActivated: Ui.openSettings("updates")
    onLiveChanged: {
        if (live)
            Updates.status();
    }
    Component.onCompleted: Updates.status()

    // Also notices a kernel installed by the automatic updates (restart required).
    Timer {
        interval: 3600000
        repeat: true
        running: root.live
        onTriggered: Updates.status()
    }
}
