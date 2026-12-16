pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Hyprland

// Hyprland 0.57 is driven by Lua: dispatchers and live options are sent as Lua snippets.
Singleton {
    id: root

    readonly property bool available: Boolean(Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE"))

    property string pendingEval: ""

    function quote(text: string): string {
        return "\"" + String(text).replace(/\\/g, "\\\\").replace(/"/g, "\\\"").replace(/\n/g, "\\n").replace(/\r/g, "\\r").replace(/\0/g, "") + "\"";
    }

    function lua(value: var): string {
        if (value === null || value === undefined)
            return "nil";
        if (typeof value === "boolean" || typeof value === "number")
            return String(value);
        if (typeof value === "string")
            return quote(value);
        if (Array.isArray(value))
            return "{ " + value.map(lua).join(", ") + " }";
        return "{ " + Object.keys(value).map(k => "[" + quote(k) + "] = " + lua(value[k])).join(", ") + " }";
    }

    function dispatch(code: string): void {
        if (available)
            Hyprland.dispatch(code);
    }

    function focusWorkspace(id: var): void {
        dispatch("hl.dsp.focus({ workspace = " + quote(String(id)) + " })");
    }

    function focusWindow(address: string): void {
        dispatch("hl.dsp.focus({ window = " + quote("address:" + normal(address)) + " })");
    }

    function closeWindow(address: string): void {
        dispatch("hl.dsp.window.close({ window = " + quote("address:" + normal(address)) + " })");
    }

    function moveWindow(address: string, workspace: var): void {
        dispatch("hl.dsp.window.move({ workspace = " + quote(String(workspace)) + ", follow = false, window = " + quote("address:" + normal(address)) + " })");
    }

    function exitSession(): void {
        dispatch("hl.dsp.exit()");
    }

    function normal(address: string): string {
        return address.startsWith("0x") ? address : "0x" + address;
    }

    // Live preview of one option, e.g. preview("decoration.rounding", 12). Coalesced to ~15 Hz.
    function preview(option: string, value: var): void {
        if (!available)
            return;
        let tree = value;
        for (const part of option.split(".").reverse())
            tree = { [part]: tree };
        pendingEval = "hl.config(" + lua(tree) + ")";
        if (!throttle.running)
            throttle.start();
    }

    function query(name: string, callback: var): void {
        Cli.exec(["hyprctl", ...name.split(" "), "-j"], result => {
            let data = null;
            try {
                data = JSON.parse(result.text);
            } catch (e) {
                result.ok = false;
            }
            callback(data, result);
        });
    }

    Timer {
        id: throttle

        interval: 66
        onTriggered: Cli.exec(["hyprctl", "eval", root.pendingEval], null)
    }
}
