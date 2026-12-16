import QtQuick
import Quickshell.Services.Mpris
import qs.services

// Media card: cover, title, progress and transport controls of the current MPRIS player.
Item {
    id: root

    property bool compact: false
    property bool tracking: visible && Media.active
    property bool held: false
    property real coverSize: compact ? 64 : 112
    // Shuffle and repeat only appear where they do not run into the elapsed and total times.
    readonly property bool roomy: !compact && info.width > 270
    readonly property MprisPlayer player: Media.player

    implicitHeight: Math.max(coverSize, info.implicitHeight)
    onTrackingChanged: sync()
    Component.onCompleted: sync()
    Component.onDestruction: {
        if (held)
            Media.positionUsers--;
    }

    function sync(): void {
        if (tracking === held)
            return;
        held = tracking;
        Media.positionUsers += held ? 1 : -1;
    }

    Empty {
        anchors.centerIn: parent
        visible: !Media.active
        icon: "music"
        text: "Aucune lecture en cours"
    }

    Cover {
        id: cover

        visible: Media.active
        width: root.coverSize
        height: root.coverSize
        radius: Theme.radiusCard
        source: Media.cover
        anchors.verticalCenter: parent.verticalCenter
    }

    Column {
        id: info

        visible: Media.active
        anchors.left: cover.right
        anchors.leftMargin: 16
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: root.compact ? 4 : 6

        Item {
            width: parent.width
            height: title.height + artist.height + 2

            Txt {
                id: title

                width: parent.width - (source.visible ? source.width + 8 : 0)
                kind: "heading"
                text: Media.title
            }

            Txt {
                id: artist

                y: title.height + 2
                width: title.width
                kind: "dim"
                size: 12
                text: [Media.artist, root.player ? root.player.trackAlbum : ""].filter(t => t).join(" · ")
            }

            Btn {
                id: source

                anchors.right: parent.right
                visible: Media.players.length > 1
                size: 24
                text: root.player ? root.player.identity : ""
                onClicked: Media.cycle()
            }
        }

        Slide {
            id: progress

            visible: root.player !== null && root.player.lengthSupported && root.player.length > 0
            width: parent.width
            height: 18
            label: "Position"
            enabled: root.player !== null && root.player.canSeek && root.player.positionSupported
            to: visible ? root.player.length : 1
            value: root.player && root.player.positionSupported ? root.player.position : 0
            onCommitted: v => root.player.position = v
        }

        Item {
            width: parent.width
            height: 34

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                visible: progress.visible
                kind: "caption"
                text: Units.track(progress.shown)
            }

            Row {
                anchors.centerIn: parent
                spacing: 8

                IconButton {
                    visible: root.roomy && root.player !== null && root.player.shuffleSupported
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    icon: "shuffle"
                    tip: "Lecture aléatoire"
                    tint: root.player && root.player.shuffle ? Theme.fg : Theme.muted
                    onClicked: root.player.shuffle = !root.player.shuffle
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 30
                    icon: "previous"
                    tip: "Précédent"
                    enabled: root.player !== null && root.player.canGoPrevious
                    onClicked: root.player.previous()
                }

                IconButton {
                    size: 34
                    active: true
                    icon: Media.playing ? "pause" : "play"
                    tip: Media.playing ? "Pause" : "Lecture"
                    enabled: root.player !== null && root.player.canTogglePlaying
                    onClicked: root.player.togglePlaying()
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 30
                    icon: "next"
                    tip: "Suivant"
                    enabled: root.player !== null && root.player.canGoNext
                    onClicked: root.player.next()
                }

                IconButton {
                    visible: root.roomy && root.player !== null && root.player.loopSupported
                    anchors.verticalCenter: parent.verticalCenter
                    size: 28
                    icon: "repeat"
                    tip: "Répétition"
                    tint: root.player && root.player.loopState !== MprisLoopState.None ? Theme.fg : Theme.muted
                    onClicked: root.player.loopState = root.player.loopState === MprisLoopState.None ? MprisLoopState.Playlist : root.player.loopState === MprisLoopState.Playlist ? MprisLoopState.Track : MprisLoopState.None
                }
            }

            Txt {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: progress.visible
                kind: "caption"
                text: Units.track(progress.to)
            }
        }
    }
}
