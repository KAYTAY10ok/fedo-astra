import QtQuick
import Quickshell
import Quickshell.Io
import qs.services

// `qs ipc call <target> <function>`, as listed in docs/CONTRACTS.md section 6.
Scope {
    IpcHandler {
        target: "bar"

        function toggle(): void {
            Ui.barHidden = !Ui.barHidden;
        }
    }

    IpcHandler {
        target: "dock"

        function toggle(): void {
            Ui.dockHidden = !Ui.dockHidden;
        }
    }

    IpcHandler {
        target: "controlcenter"

        function open(): void {
            Ui.openSettings("");
        }

        function page(name: string): void {
            Ui.openSettings(name);
        }

        function close(): void {
            Ui.settingsOpen = false;
        }

        function toggle(): void {
            if (Ui.settingsOpen)
                Ui.settingsOpen = false;
            else
                Ui.openSettings("");
        }
    }

    IpcHandler {
        target: "security"

        function open(): void {
            Ui.open("security", null, -1);
        }

        function toggle(): void {
            Ui.toggle("security", null, -1);
        }
    }

    IpcHandler {
        target: "launcher"

        function toggle(): void {
            Ui.launcherMode = "apps";
            Ui.toggle("launcher", null, -1);
        }
    }

    IpcHandler {
        target: "clipboard"

        function toggle(): void {
            Ui.launcherMode = "clipboard";
            Ui.toggle("launcher", null, -1);
        }
    }

    IpcHandler {
        target: "wallpapers"

        function toggle(): void {
            Ui.toggle("wallpapers", null, -1);
        }
    }

    IpcHandler {
        target: "power"

        function toggle(): void {
            Ui.toggle("power", null, -1);
        }
    }

    IpcHandler {
        target: "widgets"

        function edit(): void {
            Ui.editDesktopWidgets();
        }
    }

    IpcHandler {
        target: "overview"

        function toggle(): void {
            Ui.toggle("overview", null, -1);
        }
    }

    IpcHandler {
        target: "notifications"

        function toggle(): void {
            Ui.toggle("notifications", null, -1);
        }
    }

    IpcHandler {
        target: "dashboard"

        function toggle(): void {
            Ui.toggle("dashboard", null, -1);
        }
    }

    IpcHandler {
        target: "panel"

        // menu, quick, network, bluetooth, audio, battery, media
        function toggle(name: string): void {
            if (["menu", "quick", "network", "bluetooth", "audio", "battery", "media"].includes(name))
                Ui.toggle(name, null, -1);
        }
    }

    IpcHandler {
        target: "welcome"

        function open(): void {
            Ui.close();
            Ui.welcomeOpen = true;
        }
    }
}
