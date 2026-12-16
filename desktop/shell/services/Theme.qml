pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property var tokens: ({})

    readonly property string scheme: tokens.scheme || "dark"
    readonly property bool dark: scheme !== "light"
    readonly property string source: tokens.source || "mono"

    readonly property color bg: token("bg", "#0b0b0c")
    readonly property color bgAlt: token("bg_alt", "#141416")
    readonly property color surface: token("surface", "#1b1b1e")
    readonly property color surfaceAlt: token("surface_alt", "#242428")
    readonly property color fg: token("fg", "#ededed")
    readonly property color fgDim: token("fg_dim", "#a6a6ad")
    readonly property color muted: token("muted", "#6e6e76")
    readonly property color border: token("border", "#3a3a40")
    readonly property color accent: token("accent", "#d8d8d8")
    readonly property color accentFg: token("accent_fg", "#0b0b0c")
    readonly property color danger: token("danger", "#ff5f5f")
    readonly property color warning: token("warning", "#e5c07b")
    readonly property color ok: token("ok", "#9ad19a")

    readonly property string fontUi: Prefs.get("fontUi") || tokens.font_ui || "Inter"
    readonly property string fontMono: Prefs.get("fontMono") || tokens.font_mono || "JetBrains Mono"

    readonly property int radius: tokens.radius === undefined ? 8 : tokens.radius
    readonly property int radiusCard: Math.round(radius * 1.5)
    readonly property int radiusPanel: Math.round(radius * 2.25)

    // Without blur, whatever is behind a translucent panel would make its text hard to read.
    readonly property bool blurred: !ShellState.file.hyprland || !ShellState.file.hyprland.blur || ShellState.file.hyprland.blur.enabled !== false
    // A light panel over a dark wallpaper turns grey long before a dark one over a light wallpaper.
    readonly property real panelOpacity: !blurred ? Math.max(0.96, Prefs.get("panelOpacity")) : dark ? Prefs.get("panelOpacity") : 1 - (1 - Prefs.get("panelOpacity")) * 0.45
    // Panels stay translucent so that the compositor blur shows through.
    readonly property color panel: alpha(bg, panelOpacity)
    readonly property color card: alpha(fg, dark ? 0.055 : 0.05)
    readonly property color cardHover: alpha(fg, dark ? 0.10 : 0.09)
    readonly property color cardActive: alpha(fg, dark ? 0.16 : 0.14)
    readonly property color line: alpha(fg, dark ? 0.11 : 0.13)
    readonly property color lineStrong: alpha(fg, dark ? 0.26 : 0.28)
    // Behind full-screen surfaces: session menu, overview.
    readonly property color veil: alpha(bg, !blurred ? 0.94 : dark ? 0.64 : 0.86)
    readonly property color scrim: dark ? alpha("#000000", 0.46) : alpha("#f4f4f6", 0.78)

    readonly property bool animated: ShellState.animations
    readonly property int fast: animated ? 130 : 0
    readonly property int normal: animated ? 220 : 0
    readonly property int slow: animated ? 380 : 0

    function token(name: string, fallback: string): color {
        const v = tokens[name];
        return typeof v === "string" && /^#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$/.test(v) ? v : fallback;
    }

    function alpha(c: color, a: real): color {
        return Qt.rgba(c.r, c.g, c.b, a);
    }

    function mix(a: color, b: color, t: real): color {
        return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, a.a + (b.a - a.a) * t);
    }

    function hex(c: color): string {
        const part = v => Math.round(v * 255).toString(16).padStart(2, "0");
        return "#" + part(c.r) + part(c.g) + part(c.b);
    }

    FileView {
        path: Paths.generated + "/theme/colors.json"
        watchChanges: true
        blockLoading: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                root.tokens = JSON.parse(text());
            } catch (e) {
                console.warn("colors.json is not valid JSON, keeping the previous palette");
            }
        }
    }
}
