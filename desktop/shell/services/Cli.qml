pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Every system action goes through here. Results: { ok, code, data, error, text }.
Singleton {
    id: root

    // Keys of the actions in flight, so that buttons can show progress and refuse double clicks.
    property var busy: ({})

    function isBusy(key: string): bool {
        return busy[key] === true;
    }

    function setBusy(key: string, on: bool): void {
        if (!key)
            return;
        const next = Object.assign({}, busy);
        if (on)
            next[key] = true;
        else
            delete next[key];
        busy = next;
    }

    // options: { key, silent, title }
    function noctis(args: var, callback: var, options: var): void {
        const opts = options || {};
        exec(["noctis", ...args, "--json"], result => {
            let data = null;
            try {
                data = JSON.parse(result.text);
            } catch (e) {
                if (result.ok) {
                    result.ok = false;
                    result.error = "Réponse illisible de « noctis " + args.join(" ") + " »";
                }
            }
            result.data = data;
            if (data && data.ok === false)
                result.ok = false;
            if (!result.ok && data && (data.error || data.message))
                result.error = data.error || data.message;
            if (!result.ok && result.code === 3)
                result.error = result.error || "Autorisation refusée";
            if (!result.ok && !opts.silent)
                Toasts.error(opts.title || "Action impossible", result.error || "noctis a renvoyé le code " + result.code);
            if (callback)
                callback(result);
        }, opts);
    }

    // options: { key, input }. `input` is written to stdin, which keeps secrets out of argv.
    function exec(command: var, callback: var, options: var): void {
        const opts = options || {};
        setBusy(opts.key || "", true);
        runner.createObject(root, {
            command: command,
            callback: callback || null,
            busyKey: opts.key || "",
            input: opts.input || "",
            stdinEnabled: Boolean(opts.input)
        }).running = true;
    }

    Component {
        id: runner

        Process {
            id: proc

            property var callback
            property string busyKey
            property string input
            property bool wasStarted: false
            property int pending: 3
            property int exitCode: -1

            function step(): void {
                if (--pending > 0)
                    return;
                finish({
                    ok: exitCode === 0,
                    code: exitCode,
                    data: null,
                    text: out.text,
                    error: exitCode === 0 ? "" : err.text.trim()
                });
            }

            function finish(result: var): void {
                const cb = callback;
                callback = null;
                root.setBusy(busyKey, false);
                if (cb)
                    cb(result);
                destroy();
            }

            stdout: StdioCollector {
                id: out

                onStreamFinished: proc.step()
            }
            stderr: StdioCollector {
                id: err

                onStreamFinished: proc.step()
            }
            onStarted: {
                wasStarted = true;
                if (input) {
                    write(input);
                    stdinEnabled = false;
                }
            }
            onExited: code => {
                exitCode = code;
                step();
            }
            onRunningChanged: {
                if (!running && !wasStarted)
                    finish({ ok: false, code: 127, data: null, text: "", error: "Commande introuvable : " + command[0] });
            }
        }
    }
}
