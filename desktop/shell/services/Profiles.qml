pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    property var list: []
    property string current: ShellState.profileId
    property string error: ""
    readonly property bool loading: Cli.isBusy("profile-list")

    function refresh(): void {
        load(null);
    }

    function load(callback: var): void {
        Cli.noctis(["profile", "list"], result => {
            error = result.ok ? "" : result.error;
            if (result.ok) {
                const raw = Array.isArray(result.data) ? result.data : result.data.profiles || [];
                const active = raw.find(p => p.active || p.current);
                const id = typeof result.data.current === "string" ? result.data.current : active ? active.id : ShellState.profileId;
                current = id;
                list = raw.map(p => ({
                    id: p.id,
                    name: p.name || p.id,
                    description: p.description || "",
                    builtin: p.builtin === undefined ? p.origin !== "user" && p.source !== "user" : p.builtin
                }));
            }
            if (callback)
                callback(list);
        }, { key: "profile-list", title: "Profils illisibles" });
    }

    function apply(id: string, callback: var): void {
        Cli.noctis(["profile", "apply", id], result => {
            refresh();
            if (callback)
                callback(result);
        }, { key: "profile-" + id, title: "Profil non appliqué" });
    }
}
