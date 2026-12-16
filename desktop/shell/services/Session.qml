pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    readonly property var actions: [
        { id: "lock", label: "Verrouiller", icon: "lock", key: "V", confirm: false },
        { id: "suspend", label: "Mettre en veille", icon: "moon", key: "M", confirm: false },
        { id: "logout", label: "Se déconnecter", icon: "logout", key: "D", confirm: true },
        { id: "reboot", label: "Redémarrer", icon: "refresh", key: "R", confirm: true },
        { id: "shutdown", label: "Éteindre", icon: "power", key: "E", confirm: true }
    ]

    function run(id: string): void {
        Ui.close();
        if (id === "lock") {
            Quickshell.execDetached(["sh", "-c", "pidof hyprlock >/dev/null || exec hyprlock"]);
        } else if (id === "logout") {
            // uwsm stops the whole graphical session cleanly when it manages it.
            Cli.exec(["uwsm", "check", "is-active"], result => {
                if (result.ok)
                    Quickshell.execDetached(["uwsm", "stop"]);
                else
                    Hypr.exitSession();
            }, null);
        } else {
            Cli.exec(["systemctl", id === "shutdown" ? "poweroff" : id], result => {
                if (!result.ok)
                    Toasts.error("Action refusée", result.error);
            }, null);
        }
    }
}
