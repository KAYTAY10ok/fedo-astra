pragma Singleton
import QtQuick
import Quickshell

// Edits the active graphics profile. Built-in profiles are read-only, so the first change
// duplicates them into a user profile through the CLI; the JSON is then updated and re-applied.
Singleton {
    id: root

    property var pending: ({})
    property bool saving: false
    property string status: ""
    readonly property var profile: ShellState.file

    readonly property var hyprOptions: ({
        "layout": "general.layout",
        "gaps_in": "general.gaps_in",
        "gaps_out": "general.gaps_out",
        "border_size": "general.border_size",
        "rounding": "decoration.rounding",
        "active_opacity": "decoration.active_opacity",
        "inactive_opacity": "decoration.inactive_opacity",
        "fullscreen_opacity": "decoration.fullscreen_opacity",
        "dim_inactive": "decoration.dim_inactive",
        "blur": "decoration.blur",
        "shadow": "decoration.shadow"
    })

    function value(path: string, fallback: var): var {
        if (pending[path] !== undefined)
            return pending[path];
        let node = profile;
        for (const part of path.split(".")) {
            if (node === null || typeof node !== "object" || node[part] === undefined)
                return fallback;
            node = node[part];
        }
        return node;
    }

    // Immediate feedback while a control is being dragged. Nothing is written to disk.
    function preview(path: string, v: var): void {
        const parts = path.split(".");
        if (parts[0] === "shell") {
            ShellState.setDraft(parts.slice(1).join("."), v);
        } else if (parts[0] === "hyprland" && hyprOptions[parts[1]]) {
            Hypr.preview([hyprOptions[parts[1]], ...parts.slice(2)].join("."), v);
        }
    }

    function commit(path: string, v: var): void {
        preview(path, v);
        const next = Object.assign({}, pending);
        next[path] = v;
        pending = next;
        debounce.restart();
    }

    function slug(text: string): string {
        return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "profil";
    }

    function assign(target: var, path: string, v: var): void {
        const parts = path.split(".");
        let node = target;
        for (const part of parts.slice(0, -1)) {
            if (node[part] === null || typeof node[part] !== "object" || Array.isArray(node[part]))
                node[part] = {};
            node = node[part];
        }
        node[parts[parts.length - 1]] = v;
    }

    function userFile(id: string): string {
        return Paths.config + "/profiles/" + id + ".json";
    }

    function abort(message: string): void {
        saving = false;
        pending = {};
        ShellState.draft = {};
        status = message;
        Toasts.error("Profil non enregistré", message);
    }

    function flush(): void {
        if (saving) {
            debounce.restart();
            return;
        }
        const changes = pending;
        if (Object.keys(changes).length === 0)
            return;
        saving = true;
        status = "";
        withUserProfile(id => Files.readJson(userFile(id), (doc, error) => {
            if (!doc) {
                abort(error);
                return;
            }
            const before = JSON.stringify(doc, null, 2) + "\n";
            for (const path in changes)
                assign(doc, path, changes[path]);
            Files.write(userFile(id), JSON.stringify(doc, null, 2) + "\n", (ok, writeError) => {
                if (!ok) {
                    abort(writeError);
                    return;
                }
                Cli.noctis(["profile", "apply", id], result => {
                    if (!result.ok) {
                        Files.write(userFile(id), before, null);
                        abort(result.error);
                        return;
                    }
                    saving = false;
                    const left = Object.assign({}, pending);
                    for (const path in changes) {
                        if (left[path] === changes[path])
                            delete left[path];
                    }
                    pending = left;
                    Profiles.refresh();
                }, { silent: true });
            });
        }));
    }

    function withUserProfile(callback: var): void {
        Profiles.load(list => {
            const current = list.find(p => p.id === Profiles.current);
            if (!current) {
                abort("Profil actif introuvable");
                return;
            }
            if (!current.builtin) {
                callback(current.id);
                return;
            }
            let id = current.id + "-perso";
            for (let n = 2; list.some(p => p.id === id); n++)
                id = current.id + "-perso-" + n;
            Cli.noctis(["profile", "new", id, "--from", current.id], result => {
                if (!result.ok) {
                    abort(result.error);
                    return;
                }
                rename(id, current.name + " (personnalisé)", () => callback(id));
            }, { silent: true });
        });
    }

    function rename(id: string, name: string, callback: var): void {
        Files.readJson(userFile(id), (doc, error) => {
            if (!doc) {
                abort(error);
                return;
            }
            doc.name = name;
            Files.write(userFile(id), JSON.stringify(doc, null, 2) + "\n", (ok, writeError) => {
                if (ok)
                    callback();
                else
                    abort(writeError);
            });
        });
    }

    Timer {
        id: debounce

        interval: 450
        onTriggered: root.flush()
    }
}
