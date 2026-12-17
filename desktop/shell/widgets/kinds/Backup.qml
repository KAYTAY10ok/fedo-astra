import QtQuick
import qs.services
import qs.components

StatusTile {
    id: root

    property var last: null
    property bool known: false

    function refresh(): void {
        const tile = this;
        Cli.noctis(["backup", "list"], result => {
            // The widget may have been removed from the desktop in the meantime.
            if (!tile.refresh)
                return;
            tile.known = result.ok;
            const rows = result.ok ? [...(result.data.snapshots || []), ...(result.data.configs || [])] : [];
            tile.last = rows.filter(r => r.date).sort((a, b) => new Date(b.date) - new Date(a.date))[0] || null;
        }, { silent: true });
    }

    symbol: "history"
    name: "Dernière sauvegarde"
    status: !known ? "État inconnu" : last === null ? "Aucune" : Clock.ago(new Date(last.date).getTime())
    tone: known && last === null ? Theme.warning : Theme.fg
    clickable: true
    onActivated: Ui.openSettings("backup")
    onLiveChanged: {
        if (live)
            refresh();
    }
    Component.onCompleted: refresh()

    Timer {
        interval: 3600000
        repeat: true
        running: root.live
        onTriggered: root.refresh()
    }
}
