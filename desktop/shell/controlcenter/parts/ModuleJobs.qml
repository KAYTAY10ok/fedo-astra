pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.services

// Catalogue of optional modules. Installations are tracked here so that they survive the
// page, and the window, that started them.
Singleton {
    id: root

    property var list: []
    property string error: ""
    property bool loaded: false
    readonly property bool loading: Cli.isBusy("module-list")
    readonly property bool running: current !== ""

    property string current: ""
    property string verb: ""
    property string step: ""
    property var waiting: []
    // id -> error text of the last failed action
    property var failures: ({})

    // Emitted when a module leaves something for the user to do by hand.
    signal finished(string id)

    function refresh(): void {
        Cli.noctis(["module", "list"], result => {
            error = result.ok ? "" : result.error;
            loaded = true;
            if (!result.ok)
                return;
            const raw = Array.isArray(result.data) ? result.data : result.data.modules || [];
            list = raw.map(m => ({
                id: m.id,
                name: m.name || m.id,
                category: m.category_label || m.category || "Autres",
                description: m.description || "",
                kind: m.kind || "dnf",
                source: m.source || "",
                anchor: m.trust_anchor || m.gpg_fingerprint || "",
                packages: m.packages || [],
                size: m.size_hint || m.size || "",
                risk: m.risk || "",
                homepage: m.homepage || "",
                steps: m.steps || [],
                conflicts: m.conflicts || [],
                // "docs" entries explain a manual procedure: there is nothing to install.
                installable: m.installable !== false && m.kind !== "docs",
                // Flathub packages maintained by someone else than the author of the program.
                unofficial: m.flathub_verified === false,
                installed: m.installed === true
            }));
        }, { key: "module-list", silent: true });
    }

    function isQueued(id: string): bool {
        return waiting.some(j => j.id === id);
    }

    function start(action: string, id: string): void {
        if (current === id || isQueued(id))
            return;
        const next = Object.assign({}, failures);
        delete next[id];
        failures = next;
        waiting = [...waiting, { verb: action, id: id }];
        advance();
    }

    function forget(id: string): void {
        waiting = waiting.filter(j => j.id !== id);
    }

    function advance(): void {
        if (running || waiting.length === 0)
            return;
        const job = waiting[0];
        waiting = waiting.slice(1);
        verb = job.verb;
        step = "Préparation…";
        current = job.id;
        worker.createObject(root).running = true;
    }

    function finish(code: int, text: string, log: string): void {
        const id = current;
        const entry = list.find(m => m.id === id) || { name: id };
        let data = null;
        try {
            data = JSON.parse(text);
        } catch (e) {
            data = null;
        }
        if (code === 0 && (!data || data.ok !== false)) {
            const notes = data && Array.isArray(data.steps) && verb === "install" ? data.steps : [];
            const reboot = data && data.reboot_required === true ? ["Un redémarrage est nécessaire."] : [];
            Toasts.success(entry.name, [verb === "install" ? "Installation terminée." : "Module supprimé.", ...reboot].join(" "));
            if (notes.length > 0)
                finished(id);
        } else {
            const reason = code === 3 ? "Autorisation refusée" : data && data.error ? data.error : log || "noctis a renvoyé le code " + code;
            failures = Object.assign({}, failures, { [id]: reason });
            Toasts.error(entry.name, reason);
        }
        current = "";
        step = "";
        refresh();
        advance();
    }

    Component {
        id: worker

        Process {
            id: proc

            property int pending: 2
            property int exitCode: 1
            property string lastLine: ""

            function settle(): void {
                if (--pending > 0)
                    return;
                root.finish(exitCode, output.text, lastLine);
                destroy();
            }

            command: ["noctis", "module", root.verb, root.current, "--json"]
            stdout: StdioCollector {
                id: output

                onStreamFinished: proc.settle()
            }
            stderr: SplitParser {
                onRead: line => {
                    const text = line.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, "").trim();
                    if (text === "")
                        return;
                    proc.lastLine = text;
                    root.step = text;
                }
            }
            onExited: code => {
                exitCode = code;
                settle();
            }
        }
    }
}
