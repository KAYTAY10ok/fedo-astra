import QtQuick
import Quickshell
import qs.services
import qs.components

BarPill {
    id: root

    property real room: 400

    name: "Lecture en cours"
    interactive: true
    active: Ui.active === "media" && Ui.screen === QsWindow.window?.screen
    visible: Prefs.get("barMedia") && Media.active && room > 160
    gap: 8
    sidePadding: capsule ? 5 : 4
    onClicked: mouse => {
        if (mouse.button === Qt.MiddleButton)
            Media.player.togglePlaying();
        else
            Ui.toggle("media", QsWindow.window.screen, centerX());
    }
    onWheeled: delta => {
        if (delta < 0 && Media.player.canGoNext)
            Media.player.next();
        else if (delta > 0 && Media.player.canGoPrevious)
            Media.player.previous();
    }

    Connections {
        target: Ui
        enabled: root.visible

        function onLocate(name: string): void {
            if (name === "media" && Ui.screen === root.QsWindow.window?.screen)
                Ui.anchorX = root.centerX();
        }
    }

    Cover {
        anchors.verticalCenter: parent.verticalCenter
        width: 24
        height: 24
        radius: ShellState.bar.style === "floating" ? 12 : 4
        source: Media.cover
    }

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(implicitWidth, 190, root.room - 90)
        size: 12
        font.weight: Font.Medium
        text: Media.artist !== "" ? Media.title + " — " + Media.artist : Media.title
    }

    IconButton {
        anchors.verticalCenter: parent.verticalCenter
        size: 24
        icon: Media.playing ? "pause" : "play"
        tip: Media.playing ? "Pause" : "Lecture"
        enabled: Media.player !== null && Media.player.canTogglePlaying
        onClicked: Media.player.togglePlaying()
    }
}
