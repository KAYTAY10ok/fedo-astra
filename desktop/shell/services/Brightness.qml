pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property string device: ""
    property real max: 0
    property real raw: 0
    property bool primed: false
    property int target: 100
    readonly property bool available: max > 0
    readonly property real value: max > 0 ? raw / max : 0

    signal moved

    function set(v: real): void {
        if (!available)
            return;
        target = Math.round(Math.max(0.01, Math.min(1, v)) * 100);
        if (!writer.running)
            writer.running = true;
    }

    Process {
        command: ["sh", "-c", "for d in /sys/class/backlight/*; do [ -e \"$d/max_brightness\" ] && echo \"${d##*/} $(cat \"$d/max_brightness\")\"; done"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: {
                const first = text.trim().split("\n")[0];
                if (first) {
                    root.device = first.split(" ")[0];
                    root.max = Number(first.split(" ")[1]);
                }
            }
        }
    }

    Process {
        id: writer

        property int sent: -1

        command: ["brightnessctl", "-q", "-d", root.device, "set", root.target + "%"]
        onStarted: sent = root.target
        onExited: {
            if (sent !== root.target)
                running = true;
        }
    }

    FileView {
        path: root.device ? "/sys/class/backlight/" + root.device + "/brightness" : ""
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            root.raw = Number(text());
            if (root.primed)
                root.moved();
            root.primed = true;
        }
    }
}
