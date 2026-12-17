pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Spectrum shared by every visualiser. cava only runs while one is visible and sound is playing.
Singleton {
    id: root

    property int users: 0
    readonly property int bars: 48
    readonly property bool wanted: users > 0 && Audio.playing
    property bool configured: false
    property bool missing: false
    property var levels: []

    onWantedChanged: {
        if (wanted && !configured)
            config.setText(config.content);
        if (!wanted)
            levels = [];
    }

    FileView {
        id: config

        // Fedora builds cava without its PipeWire input: pipewire-pulseaudio answers the pulse one.
        readonly property string content: "[general]\nbars = " + root.bars + "\nframerate = 30\nsleep_timer = 5\n" + "[input]\nmethod = pulse\nsource = auto\n" + "[output]\nmethod = raw\nraw_target = /dev/stdout\ndata_format = ascii\nascii_max_range = 100\nchannels = mono\n" + "[smoothing]\nnoise_reduction = 70\n"

        path: Paths.runtime + "/cava.conf"
        preload: false
        printErrors: false
        onSaved: root.configured = true
        onSaveFailed: root.missing = true
    }

    Process {
        command: ["cava", "-p", Paths.runtime + "/cava.conf"]
        running: root.wanted && root.configured && !root.missing
        stdout: SplitParser {
            onRead: line => {
                const values = line.split(";");
                values.length = root.bars;
                root.levels = values.map(v => Number(v) / 100 || 0);
            }
        }
        // A non-zero status that follows our own SIGTERM is not a failure.
        onExited: (code, status) => {
            if (code !== 0 && status === 0)
                root.missing = true;
        }
    }
}
