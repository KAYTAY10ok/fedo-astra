pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Preferences that belong to the shell only (the graphics profile holds everything else).
// Stored in ~/.config/noctis/shell/prefs.json.
Singleton {
    id: root

    readonly property var defaults: ({
        dockFavorites: ["kitty", "firefox", "org.kde.dolphin", "org.keepassxc.KeePassXC"],
        dockMagnify: true,
        barCenter: "",
        barSeconds: false,
        barTitle: true,
        barMedia: true,
        panelOpacity: 0.8,
        fontUi: "",
        fontMono: "",
        dnd: false,
        notificationSeconds: 6,
        notificationSide: "right",
        weatherEnabled: false,
        weatherCity: "",
        weatherPlace: null,
        maxVolume: 1.0,
        wallpaperAutoColors: false,
        extraWallpapers: [],
        calendarWeekNumbers: false,
        welcomeDone: false
    })
    property var values: ({})
    property bool ready: false

    function get(key: string): var {
        const v = values[key];
        return v === undefined ? defaults[key] : v;
    }

    function set(key: string, value: var): void {
        const next = Object.assign({}, values);
        next[key] = value;
        values = next;
        save.restart();
    }

    FileView {
        id: file

        path: Paths.config + "/shell/prefs.json"
        blockLoading: true
        atomicWrites: true
        printErrors: false
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                root.values = JSON.parse(text());
            } catch (e) {
                console.warn("prefs.json is not valid JSON, using defaults");
            }
            root.ready = true;
        }
        onLoadFailed: root.ready = true
    }

    Timer {
        id: save

        interval: 250
        onTriggered: file.setText(JSON.stringify(root.values, null, 2) + "\n")
    }
}
