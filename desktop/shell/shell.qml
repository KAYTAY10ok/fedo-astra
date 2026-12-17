//@ pragma UseQApplication
import QtQuick
import Quickshell
import Quickshell.Io
import qs.services
import qs.components
import qs.bar
import qs.dock
import qs.popups
import qs.dashboard
import qs.securitycenter
import qs.notifications
import qs.osd
import qs.power
import qs.launcher
import qs.overview
import qs.wallpapers
// The surfaces of these three are loaded by file name below. The imports are still needed:
// Quickshell only resolves types in directories it can reach from this file.
import qs.controlcenter
import qs.widgets
import qs.welcome

ShellRoot {
    id: root

    readonly property bool welcomeDone: Prefs.get("welcomeDone") === true

    onWelcomeDoneChanged: {
        if (welcomeDone && Ui.welcomeOpen)
            Cli.noctis(["welcome", "done"], null, { silent: true });
    }

    Variants {
        model: ShellState.loaded && ShellState.bar.enabled ? Quickshell.screens : []

        Bar {}
    }

    Variants {
        model: ShellState.loaded && ShellState.dock.enabled ? Quickshell.screens : []

        Dock {}
    }

    SurfaceLoader {
        wanted: Ui.active === "menu"

        MenuPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "dashboard"

        Dashboard {}
    }

    SurfaceLoader {
        wanted: Ui.active === "media"

        MediaPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "network"

        NetworkPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "bluetooth"

        BluetoothPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "audio"

        AudioPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "battery"

        BatteryPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "quick"

        QuickPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "tray"

        TrayPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "security"

        SecurityPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "notifications"

        NotificationsPopup {}
    }

    SurfaceLoader {
        wanted: Ui.active === "power"

        PowerMenu {}
    }

    SurfaceLoader {
        wanted: Ui.active === "launcher"

        Launcher {}
    }

    SurfaceLoader {
        wanted: Ui.active === "overview"

        Overview {}
    }

    SurfaceLoader {
        wanted: Ui.active === "wallpapers"

        WallpaperPicker {}
    }

    SurfaceLoader {
        wanted: Notifs.popups.length > 0 || Toasts.items.length > 0

        PopupStack {}
    }

    SurfaceLoader {
        wanted: OsdState.shown

        Osd {}
    }

    OptionalSurface {
        file: "widgets/WidgetLayer.qml"
        wanted: ShellState.loaded && (Ui.editWidgets || ShellState.widgets.some(w => w.enabled !== false))
        onFailed: Ui.editWidgets = false
    }

    OptionalSurface {
        file: "controlcenter/ControlCenter.qml"
        title: "Centre de contrôle"
        wanted: Ui.settingsOpen
        onFailed: Ui.settingsOpen = false
    }

    OptionalSurface {
        file: "welcome/Welcome.qml"
        title: "Bienvenue"
        wanted: Ui.welcomeOpen
        onFailed: Ui.welcomeOpen = false
    }

    // First session. "noctis welcome" remembers it for the account; the shell preference is only
    // used when the command does not answer.
    Timer {
        interval: 1500
        running: Prefs.ready && ShellState.loaded
        onTriggered: Cli.noctis(["welcome", "status"], result => {
            const done = result.ok && result.data && result.data.done !== undefined ? result.data.done === true : Prefs.get("welcomeDone");
            if (!done)
                Ui.welcomeOpen = true;
        }, { silent: true })
    }

    Ipc {}
}
