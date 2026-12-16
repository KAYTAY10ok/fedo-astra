pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    property bool known: false
    property int available: 0
    property int security: 0
    property var packages: []
    property string lastCheck: ""
    property bool rebootRequired: false
    readonly property bool checking: Cli.isBusy("update-check")
    readonly property bool applying: Cli.isBusy("update-apply")

    function absorb(data: var): void {
        if (!data)
            return;
        const list = data.packages || data.updates || [];
        packages = Array.isArray(list) ? list.map(p => typeof p === "string" ? { name: p, version: "", security: false } : { name: p.name, version: p.version || p.new || "", security: p.security === true || p.type === "security" }) : [];
        available = typeof data.available === "number" ? data.available : typeof data.count === "number" ? data.count : packages.length;
        security = typeof data.security === "number" ? data.security : packages.filter(p => p.security).length;
        lastCheck = data.last_check || data.checked || "";
        rebootRequired = data.reboot_required === true;
        // "available" is null until the first check.
        known = data.available !== null;
    }

    function status(): void {
        Cli.noctis(["update", "status"], result => {
            if (result.ok)
                absorb(result.data);
        }, { silent: true, key: "update-status" });
    }

    function check(): void {
        Cli.noctis(["update", "check"], result => {
            if (result.ok)
                absorb(result.data);
        }, { key: "update-check", title: "Recherche de mises à jour" });
    }

    function apply(): void {
        Cli.noctis(["update", "apply"], result => {
            if (result.ok)
                Toasts.success("Mises à jour installées", "");
            status();
        }, { key: "update-apply", title: "Mise à jour" });
    }
}
