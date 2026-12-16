pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Profile-driven layout, written by `noctis profile apply`.
Singleton {
    id: root

    property var file: ({})
    // Values being dragged in the settings window; they win until the profile is applied again.
    property var draft: ({})
    property bool loaded: false

    readonly property var shell: file.shell || {}
    readonly property string profileId: file.id || file.graphics_profile || ""
    readonly property string profileName: file.name || profileId

    readonly property var bar: ({
        enabled: pick("bar.enabled", true),
        style: pick("bar.style", "floating"),
        position: pick("bar.position", "top") === "bottom" ? "bottom" : "top",
        autohide: pick("bar.autohide", false),
        // What sits in the middle: "clock" or "workspaces". The mono look centres the workspaces.
        center: Prefs.get("barCenter") || pick("bar.center", /^mono\b/.test(profileId) || file.extends === "mono" ? "workspaces" : "clock")
    })
    readonly property var dock: ({
        enabled: pick("dock.enabled", true),
        autohide: pick("dock.autohide", false),
        size: pick("dock.size", 48),
        position: ["left", "right"].includes(pick("dock.position", "bottom")) ? pick("dock.position", "bottom") : "bottom"
    })
    readonly property var widgets: pick("widgets", [])
    readonly property bool animations: pick("animations", true)
    // Height of the bar surface, outer margin included.
    readonly property int barExtent: !bar.enabled ? 0 : bar.style === "floating" ? 44 : bar.style === "minimal" ? 26 : 34
    readonly property int refreshMs: Math.max(500, pick("monitor_refresh_ms", 1000))

    function pick(path: string, fallback: var): var {
        if (draft[path] !== undefined)
            return draft[path];
        let node = shell;
        for (const part of path.split(".")) {
            if (node === null || typeof node !== "object" || node[part] === undefined)
                return fallback;
            node = node[part];
        }
        return node;
    }

    function setDraft(path: string, value: var): void {
        const next = Object.assign({}, draft);
        next[path] = value;
        draft = next;
    }

    FileView {
        path: Paths.generated + "/shell/state.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                const data = JSON.parse(text());
                // Accept the bare "shell" object as well as the complete profile.
                root.file = data.shell ? data : Object.assign({}, data, { shell: data });
                root.draft = {};
            } catch (e) {
                console.warn("state.json is not valid JSON, keeping the previous layout");
            }
            root.loaded = true;
        }
        onLoadFailed: root.loaded = true
    }
}
