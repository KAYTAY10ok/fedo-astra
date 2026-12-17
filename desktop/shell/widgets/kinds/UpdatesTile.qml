import QtQuick
import qs.services
import qs.components

StatusTile {
    symbol: Updates.known && Updates.available === 0 ? "check" : "download"
    name: Updates.security > 0 ? "Mises à jour · " + Updates.security + " de sécurité" : "Mises à jour"
    status: !Updates.known ? "État inconnu" : Updates.rebootRequired ? "Redémarrage requis" : Updates.available === 0 ? "Système à jour" : Updates.available + (Updates.available > 1 ? " disponibles" : " disponible")
    tone: Updates.security > 0 || Updates.rebootRequired ? Theme.warning : Theme.fg
    clickable: true
    onActivated: Ui.openSettings("updates")
    Component.onCompleted: {
        if (!Updates.known)
            Updates.status();
    }
}
