pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Services.Mpris

Singleton {
    id: root

    property string preferred: ""
    readonly property var players: Mpris.players.values
    readonly property MprisPlayer player: players.find(p => p.dbusName === preferred) || players.find(p => p.isPlaying) || players[0] || null
    readonly property bool active: player !== null && (player.trackTitle !== "" || player.isPlaying)
    readonly property bool playing: player !== null && player.isPlaying
    readonly property string title: player ? player.trackTitle || player.identity : ""
    readonly property string artist: player ? player.trackArtist || "" : ""
    readonly property string cover: player ? player.trackArtUrl || "" : ""

    // MPRIS does not push the position; visible progress bars register here.
    property int positionUsers: 0

    function cycle(): void {
        if (players.length > 1)
            preferred = players[(players.indexOf(player) + 1) % players.length].dbusName;
    }

    Timer {
        interval: 1000
        repeat: true
        running: root.positionUsers > 0 && root.playing
        onTriggered: root.player.positionChanged()
    }
}
