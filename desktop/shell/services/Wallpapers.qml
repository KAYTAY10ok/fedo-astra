pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    property var list: []
    property string current: ""
    property bool paused: false
    property string currentType: ""
    property string error: ""
    readonly property bool loading: Cli.isBusy("wallpaper-list")

    // path -> colour bucket, filled by the thumbnails as they are decoded.
    property var buckets: ({})

    function isVideo(path: string): bool {
        return /\.(mp4|webm|mkv|mov|avi|gif)$/i.test(path);
    }

    function isSupported(path: string): bool {
        return isVideo(path) || /\.(png|jpe?g|webp|avif|jxl|bmp)$/i.test(path);
    }

    function title(file: string): string {
        const text = Paths.baseName(file).replace(/\.[^.]+$/, "").replace(/^noctis[-_ ]/, "").replace(/[-_]+/g, " ").trim();
        return text.charAt(0).toUpperCase() + text.slice(1);
    }

    function load(): void {
        Cli.noctis(["wallpaper", "list"], result => {
            error = result.ok ? "" : result.error;
            if (!result.ok)
                return;
            const raw = Array.isArray(result.data) ? result.data : result.data.wallpapers || [];
            const entries = raw.map(w => typeof w === "string" ? { path: w } : w);
            const known = new Set(entries.map(w => w.path));
            for (const path of Prefs.get("extraWallpapers")) {
                if (!known.has(path))
                    entries.push({ path: path });
            }
            list = entries.map(w => ({
                path: w.path,
                name: title(w.name || w.path),
                video: w.type ? w.type === "video" : isVideo(w.path)
            }));
            if (typeof result.data.current === "string")
                current = result.data.current;
            status();
        }, { key: "wallpaper-list", title: "Fonds d'écran" });
    }

    function status(): void {
        Cli.noctis(["wallpaper", "status"], result => {
            if (!result.ok || !result.data)
                return;
            const d = result.data;
            const path = d.current || d.path || (d.wallpaper ? d.wallpaper.path : "");
            if (typeof path === "string" && path)
                current = path;
            paused = d.paused === true;
            currentType = d.type || (isVideo(current) ? "video" : "image");
        }, { silent: true });
    }

    function apply(path: string, monitor: string): void {
        const args = ["wallpaper", "set", path];
        if (monitor)
            args.push("--monitor", monitor);
        Cli.noctis(args, result => {
            if (!result.ok)
                return;
            if (!monitor)
                current = path;
            if (Prefs.get("wallpaperAutoColors"))
                Cli.noctis(["theme", "from-wallpaper", path], null, { title: "Couleurs du fond d'écran" });
        }, { key: "wallpaper-set", title: "Fond d'écran non appliqué" });
    }

    function add(path: string): void {
        if (!isSupported(path)) {
            Toasts.error("Format non pris en charge", Paths.baseName(path));
            return;
        }
        if (!list.some(w => w.path === path)) {
            Prefs.set("extraWallpapers", [...Prefs.get("extraWallpapers").filter(p => p !== path), path]);
            list = [...list, { path: path, name: title(path), video: isVideo(path) }];
        }
        apply(path, "");
    }

    function next(): void {
        Cli.noctis(["wallpaper", "next"], () => status(), { key: "wallpaper-set", title: "Fond d'écran" });
    }

    function setPaused(on: bool): void {
        Cli.noctis(["wallpaper", on ? "pause" : "resume"], () => status(), { key: "wallpaper-pause", title: "Fond animé" });
    }

    // Maps a colour to one of the filter dots.
    function bucketOf(c: color): string {
        if (c.hsvSaturation < 0.16 || c.hsvValue < 0.1)
            return c.hslLightness > 0.6 ? "clair" : "gris";
        const h = c.hsvHue * 360;
        if (h < 18 || h >= 340)
            return "rouge";
        if (h < 48)
            return "orange";
        if (h < 70)
            return "jaune";
        if (h < 165)
            return "vert";
        if (h < 250)
            return "bleu";
        return "violet";
    }

    function setBucket(path: string, bucket: string): void {
        if (buckets[path] === bucket)
            return;
        const next = Object.assign({}, buckets);
        next[path] = bucket;
        buckets = next;
    }
}
