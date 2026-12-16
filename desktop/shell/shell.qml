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

ShellRoot {
    id: root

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

    Ipc {}
}
