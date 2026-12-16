pragma Singleton
import QtQuick
import Quickshell

// History kept by cliphist. Entries are only read when a list is visible.
Singleton {
    id: root

    property var items: []
    property bool available: true
    readonly property bool loading: Cli.isBusy("cliphist")

    function refresh(): void {
        Cli.exec(["cliphist", "list"], result => {
            available = result.code !== 127;
            items = result.text.split("\n").filter(l => l).slice(0, 200).map(line => {
                const tab = line.indexOf("\t");
                const preview = line.slice(tab + 1);
                const binary = preview.match(/^\[\[ binary data (.+?) (\w+) (\d+x\d+) \]\]$/);
                return {
                    line: line,
                    id: line.slice(0, tab),
                    text: binary ? "Image " + binary[2].toUpperCase() + " " + binary[3] : preview.trim(),
                    detail: binary ? binary[1] : "",
                    image: Boolean(binary)
                };
            });
        }, { key: "cliphist" });
    }

    function copy(item: var): void {
        Quickshell.execDetached(["sh", "-c", "cliphist decode \"$1\" | wl-copy", "sh", item.id]);
    }

    function remove(item: var): void {
        Cli.exec(["cliphist", "delete"], refresh, { input: item.line + "\n" });
    }

    function wipe(): void {
        Cli.exec(["cliphist", "wipe"], refresh, null);
    }
}
