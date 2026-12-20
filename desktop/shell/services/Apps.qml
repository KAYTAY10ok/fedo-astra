pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "../lib/fuzzy.js" as Fuzzy

Singleton {
    id: root

    readonly property var all: DesktopEntries.applications.values.filter(a => !a.noDisplay)
    property var usage: ({})

    function find(id: string): var {
        return DesktopEntries.byId(id) || DesktopEntries.heuristicLookup(id);
    }

    function icon(name: string): string {
        if (!name)
            return "";
        // Quickshell draws a checkerboard for names the theme does not have: look them up first.
        if (name.startsWith("image://icon/") && !name.includes("?"))
            return Quickshell.iconPath(name.slice(13), true);
        if (name.startsWith("/") || name.startsWith("file:") || name.startsWith("image:"))
            return name.startsWith("/") ? Paths.fileUrl(name) : name;
        return Quickshell.iconPath(name, true);
    }

    function iconFor(appId: string): string {
        return themedIcon(appId) || icon("application-x-executable");
    }

    // Without the generic fallback, for views that draw their own placeholder.
    function themedIcon(appId: string): string {
        const entry = find(appId);
        return icon(entry ? entry.icon : appId) || icon(appId.toLowerCase());
    }

    // The shell's own windows (Réglages, Bienvenue) have no desktop entry.
    function isShell(appId: string): bool {
        return appId.toLowerCase() === "org.quickshell";
    }

    function launch(entry: var): void {
        if (!entry)
            return;
        const next = Object.assign({}, usage);
        const old = next[entry.id] || { count: 0, last: 0 };
        next[entry.id] = { count: old.count + 1, last: Date.now() };
        usage = next;
        file.setText(JSON.stringify(usage));
        const command = entry.runInTerminal ? ["kitty", "--", ...entry.command] : entry.command;
        Quickshell.execDetached({ command: command, workingDirectory: entry.workingDirectory || Paths.home });
    }

    function openPath(path: string): void {
        Quickshell.execDetached(["xdg-open", path]);
    }

    function edit(path: string): void {
        Quickshell.execDetached(["sh", "-c", "exec kitty -- \"${EDITOR:-nano}\" \"$1\"", "sh", path]);
    }

    // Frequency with a two-week half-life.
    function weight(id: string): real {
        const u = usage[id];
        return u ? u.count * Math.pow(0.5, (Date.now() - u.last) / 1.2e9) : 0;
    }

    function search(text: string): var {
        const query = text.trim();
        const scored = [];
        for (const app of all) {
            const score = query === "" ? 1 : Math.max(Fuzzy.score(query, app.name) * 3, Fuzzy.score(query, app.genericName) * 1.6, Fuzzy.score(query, app.keywords.join(" ")) * 1.2, Fuzzy.score(query, app.id));
            if (score > 0)
                scored.push({ app: app, score: score * (1 + Math.min(1.5, Math.log2(1 + weight(app.id)) * 0.35)) });
        }
        scored.sort((a, b) => b.score - a.score || a.app.name.localeCompare(b.app.name));
        return scored.map(s => s.app);
    }

    function windowsOf(entryId: string): var {
        return ToplevelManager.toplevels.values.filter(t => matches(t.appId, entryId));
    }

    function matches(appId: string, entryId: string): bool {
        if (appId.toLowerCase() === entryId.toLowerCase())
            return true;
        const entry = DesktopEntries.heuristicLookup(appId);
        return entry !== null && entry.id === entryId;
    }

    FileView {
        id: file

        path: Paths.state + "/usage.json"
        atomicWrites: true
        printErrors: false
        onLoaded: {
            try {
                root.usage = JSON.parse(text());
            } catch (e) {
                root.usage = {};
            }
        }
    }
}
