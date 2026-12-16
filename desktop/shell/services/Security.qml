pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import "../lib/sockets.js" as Sockets

Singleton {
    id: root

    readonly property var fallbackLevels: [
        { id: "daily", name: "Quotidien", description: "" },
        { id: "secure-network", name: "Réseau sécurisé", description: "" },
        { id: "lockdown", name: "Verrouillage", description: "" }
    ]

    property bool known: false
    property var state: ({})
    property var levels: fallbackLevels
    property var vpns: []
    property string vpnError: ""
    property var connections: []
    property bool connectionsReady: false
    property int connectionUsers: 0
    property var lastCut: null

    readonly property string level: state.profile || "daily"
    readonly property string levelName: (levels.find(l => l.id === level) || { name: level }).name
    readonly property bool cut: state.network_cut === true || state.panic === true
    readonly property var vpn: state.vpn || ({ active: false, name: null, killswitch: false })

    readonly property var alerts: {
        if (!known)
            return [{ kind: "warning", text: "État de sécurité inconnu : le service d'état n'a pas encore écrit son rapport." }];
        const found = [];
        if (cut)
            found.push({ kind: "danger", text: "Toutes les communications sont coupées." });
        if (state.selinux && state.selinux !== "enforcing")
            found.push({ kind: "danger", text: "SELinux n'est pas en mode enforcing (" + state.selinux + ")." });
        if (state.firewall && state.firewall !== "running")
            found.push({ kind: "danger", text: "Le pare-feu n'est pas actif (" + state.firewall + ")." });
        if (vpn.killswitch && !vpn.active && !cut)
            found.push({ kind: "warning", text: "La coupure d'urgence du VPN bloque le trafic : aucun VPN n'est actif." });
        for (const a of state.alerts || [])
            found.push(typeof a === "string" ? { kind: "warning", text: a } : { kind: a.kind || a.level || "warning", text: a.text || a.message || "" });
        return found;
    }
    readonly property bool alarming: alerts.some(a => a.kind === "danger")
    readonly property string icon: cut ? "shield-off" : alarming ? "shield-alert" : level === "lockdown" ? "shield-lock" : level === "secure-network" ? "shield-check" : "shield"

    function refresh(): void {
        Cli.noctis(["security", "current"], result => {
            if (result.ok && result.data)
                absorb(result.data);
        }, { silent: true });
    }

    function absorb(data: var): void {
        const doc = data.state || data.security || data;
        if (doc.profile) {
            state = doc;
            known = true;
        }
    }

    function loadLevels(): void {
        Cli.noctis(["security", "list"], result => {
            const raw = result.ok ? Array.isArray(result.data) ? result.data : result.data.profiles || [] : [];
            if (raw.length > 0)
                levels = raw.map(p => ({ id: p.id, name: p.name || p.id, description: p.description || "", details: p.details || p.settings || null }));
        }, { silent: true });
    }

    function loadVpns(): void {
        Cli.noctis(["vpn", "list"], result => {
            vpnError = result.ok ? "" : result.error;
            const raw = result.ok ? Array.isArray(result.data) ? result.data : result.data.vpns || result.data.connections || [] : [];
            vpns = raw.map(v => ({ name: v.name, type: v.type || "", active: Boolean(v.active) || (vpn.active && vpn.name === v.name) }));
        }, { silent: true });
    }

    function setLevel(id: string): void {
        Cli.noctis(["security", "apply", id], result => {
            refresh();
            if (result.ok)
                Toasts.success("Niveau de sécurité", (levels.find(l => l.id === id) || { name: id }).name);
        }, { key: "security", title: "Niveau non appliqué" });
    }

    function setVpn(name: string, up: bool): void {
        Cli.noctis(up ? ["vpn", "up", name] : ["vpn", "down"], () => {
            refresh();
            loadVpns();
        }, { key: "vpn-" + name, title: "VPN « " + name + " »" });
    }

    function setKillswitch(on: bool): void {
        Cli.noctis(["vpn", "killswitch", on ? "on" : "off"], refresh, { key: "killswitch", title: "Coupure d'urgence du VPN" });
    }

    function importVpn(path: string, callback: var): void {
        const type = path.toLowerCase().endsWith(".ovpn") ? "openvpn" : "wireguard";
        Cli.exec(["nmcli", "connection", "import", "type", type, "file", path], result => {
            if (result.ok)
                Toasts.success("VPN importé", Paths.baseName(path));
            else
                Toasts.error("Import du VPN impossible", result.error);
            loadVpns();
            if (callback)
                callback(result.ok);
        }, { key: "vpn-import" });
    }

    function cutAll(): void {
        lastCut = null;
        Cli.noctis(["net", "kill"], result => {
            lastCut = report(result, true);
            refresh();
        }, { key: "cut", title: "Coupure incomplète" });
    }

    function restoreAll(): void {
        Cli.noctis(["net", "restore"], result => {
            lastCut = report(result, false);
            refresh();
        }, { key: "cut", title: "Rétablissement impossible" });
    }

    function report(result: var, kill: bool): var {
        const data = result.data || {};
        const raw = data.checks || data.verification || [];
        const list = Array.isArray(raw) ? raw : Object.keys(raw).map(k => ({ label: k, ok: raw[k] === true || raw[k] === "ok", detail: typeof raw[k] === "string" ? raw[k] : "" }));
        return {
            kill: kill,
            ok: result.ok && data.verified !== false,
            error: result.error,
            checks: list.map(c => ({ label: c.label || c.name || c.id || "", ok: c.ok !== undefined ? c.ok : c.status === "ok", detail: c.detail || c.message || "" }))
        };
    }

    FileView {
        path: Paths.run + "/security-state.json"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            try {
                root.absorb(JSON.parse(text()));
            } catch (e) {
                console.warn("security-state.json is not valid JSON");
            }
        }
        onLoadFailed: root.refresh()
    }

    Timer {
        interval: Math.max(3000, ShellState.refreshMs)
        running: root.connectionUsers > 0
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            if (!scan.running)
                scan.running = true;
        }
    }

    Process {
        id: scan

        command: ["ss", "-tunpH"]
        stdout: StdioCollector {
            onStreamFinished: {
                root.connections = Sockets.parse(text);
                root.connectionsReady = true;
            }
        }
    }
}
