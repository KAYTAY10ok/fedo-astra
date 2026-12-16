pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    readonly property string home: Quickshell.env("HOME")
    // Empty on an installed system; the test bench points it at a disposable tree.
    readonly property string prefix: Quickshell.env("NOCTIS_PREFIX") || ""

    readonly property string share: prefix + "/usr/share/noctis"
    readonly property string etc: prefix + "/etc/noctis"
    readonly property string run: prefix + "/run/noctis"

    readonly property string configRoot: Quickshell.env("XDG_CONFIG_HOME") || home + "/.config"
    readonly property string config: configRoot + "/noctis"
    readonly property string generated: config + "/generated"
    readonly property string state: (Quickshell.env("XDG_STATE_HOME") || home + "/.local/state") + "/noctis/shell"
    readonly property string cache: (Quickshell.env("XDG_CACHE_HOME") || home + "/.cache") + "/noctis/shell"
    readonly property string runtime: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/noctis-shell"
    readonly property string userLua: configRoot + "/hypr/user.lua"

    function pretty(path: string): string {
        return path.startsWith(home + "/") ? "~" + path.slice(home.length) : path;
    }

    function expand(path: string): string {
        const p = path.trim().replace(/^file:\/\//, "");
        return p === "~" || p.startsWith("~/") ? home + p.slice(1) : p;
    }

    function fileUrl(path: string): string {
        return path ? "file://" + path.split("/").map(encodeURIComponent).join("/") : "";
    }

    function fromUrl(url: string): string {
        return decodeURIComponent(String(url).replace(/^file:\/\//, ""));
    }

    function baseName(path: string): string {
        return path.slice(path.lastIndexOf("/") + 1);
    }

    Component.onCompleted: Quickshell.execDetached(["mkdir", "-p", state, cache, runtime, config + "/shell"])
}
