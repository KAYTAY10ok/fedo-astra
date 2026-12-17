pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Hyprland

// Which surface is open, and where. Only one transient surface can be open at a time.
Singleton {
    id: root

    // "", "launcher", "wallpapers", "power", "overview", or the name of a bar popup.
    property string active: ""
    property var screen: null
    property real anchorX: -1
    property string launcherMode: "apps"
    property var trayItem: null

    property bool settingsOpen: false
    property string settingsPage: "profiles"
    property bool welcomeOpen: false
    property bool editWidgets: false
    property bool barHidden: false
    property bool dockHidden: false

    readonly property var focusedScreen: {
        const name = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "";
        return Quickshell.screens.find(s => s.name === name) || Quickshell.screens[0] || null;
    }

    // Asks the bar where the indicator of a popup is, for popups opened with the keyboard.
    signal locate(string name)

    function open(name: string, onScreen: var, x: real): void {
        screen = onScreen || focusedScreen;
        anchorX = x === undefined || isNaN(x) ? -1 : x;
        if (anchorX < 0)
            locate(name);
        active = name;
    }

    function toggle(name: string, onScreen: var, x: real): void {
        if (active === name && (!onScreen || onScreen === screen))
            close();
        else
            open(name, onScreen, x);
    }

    function close(): void {
        active = "";
    }

    function openSettings(page: string): void {
        if (page)
            settingsPage = page;
        close();
        editWidgets = false;
        settingsOpen = true;
    }

    function openWelcome(): void {
        close();
        settingsOpen = false;
        editWidgets = false;
        welcomeOpen = true;
    }

    function editDesktopWidgets(): void {
        close();
        settingsOpen = false;
        editWidgets = true;
    }
}
