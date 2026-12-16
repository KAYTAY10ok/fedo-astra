pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    property string kind: "volume"
    property bool shown: false
    property bool armed: false
    readonly property real value: kind === "brightness" ? Brightness.value : kind === "mic" ? Audio.sourceVolume : Audio.volume
    readonly property bool muted: kind === "volume" ? Audio.muted : kind === "mic" ? Audio.sourceMuted : false
    readonly property string icon: kind === "brightness" ? "sun" : kind === "mic" ? (muted ? "mic-off" : "mic") : Audio.icon

    function show(what: string): void {
        // Stay quiet while the devices are being discovered, and when a panel already shows the value.
        if (!armed || ["audio", "quick"].includes(Ui.active) || (Ui.settingsOpen && ["audio", "display"].includes(Ui.settingsPage)))
            return;
        kind = what;
        shown = true;
        hide.restart();
    }

    Connections {
        target: Audio

        function onVolumeChanged(): void {
            root.show("volume");
        }

        function onMutedChanged(): void {
            root.show("volume");
        }

        function onSourceMutedChanged(): void {
            root.show("mic");
        }

        function onSinkChanged(): void {
            root.armed = false;
            arm.restart();
        }
    }

    Connections {
        target: Brightness

        function onMoved(): void {
            root.show("brightness");
        }
    }

    Timer {
        id: arm

        interval: 1500
        running: true
        onTriggered: root.armed = true
    }

    Timer {
        id: hide

        interval: 1500
        onTriggered: root.shown = false
    }
}
