import QtQuick
import qs.services
import qs.components

StatusTile {
    id: root

    property var last: null
    property bool known: false
    // null when an ordinary user may not list the system snapshots.
    property bool snapshotsHidden: false

    function refresh(): void {
        const tile = this;
        Cli.noctis(["backup", "list"], result => {
            // The widget may have been removed from the desktop in the meantime.
            if (!tile.refresh)
                return;
            tile.known = result.ok;
            // Automatic rollback points (kind "point") sit on the same disk: they are not backups.
            const archives = result.ok ? (result.data.configs || []).filter(r => r.kind === "archive") : [];
            const rows = result.ok ? [...(result.data.snapshots || []), ...archives] : [];
            tile.snapshotsHidden = result.ok && !Array.isArray(result.data.snapshots);
            tile.last = rows.filter(r => r.date).sort((a, b) => new Date(b.date) - new Date(a.date))[0] || null;
        }, { silent: true });
    }

    symbol: "history"
    name: "Dernière sauvegarde"
    status: !known ? "État inconnu" : last !== null ? Clock.ago(new Date(last.date).getTime()) : snapshotsHidden ? "Instantanés : non lisibles" : "Aucune"
    tone: known && last === null && !snapshotsHidden ? Theme.warning : Theme.fg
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
