pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Networking

// Wi-Fi comes from the Quickshell NetworkManager binding; wired links, VPN profiles and
// password prompts go through nmcli, refreshed by `nmcli monitor` events instead of polling.
Singleton {
    id: root

    readonly property bool available: Networking.backend === NetworkBackendType.NetworkManager
    readonly property var wifi: Networking.devices.values.find(d => d.type === DeviceType.Wifi) || null
    readonly property bool wifiEnabled: Networking.wifiEnabled
    readonly property var networks: {
        if (!wifi)
            return [];
        return wifi.networks.values.filter(n => n.name !== "").sort((a, b) => Number(b.connected) - Number(a.connected) || Number(b.known) - Number(a.known) || b.signalStrength - a.signalStrength);
    }
    readonly property var current: networks.find(n => n.connected) || null

    property var links: []
    property bool networkingEnabled: true
    readonly property var wired: links.filter(l => l.type === "ethernet")
    readonly property var wiredActive: wired.find(l => l.connected) || null
    readonly property bool online: wiredActive !== null || current !== null

    readonly property string icon: !networkingEnabled ? "offline" : wiredActive ? "ethernet" : current ? "wifi" : wifi && wifiEnabled ? "wifi-none" : "wifi-off"
    readonly property string label: !networkingEnabled ? "Hors ligne" : wiredActive ? "Filaire" : current ? current.name : wifi && !wifiEnabled ? "Wi-Fi coupé" : "Non connecté"

    property string passwordFor: ""
    property string connecting: ""
    property string lastError: ""
    // Saved network being activated by NetworkManager itself, watched for a failure.
    property var activating: null
    property bool activationStarted: false

    function isSecure(network: var): bool {
        return network.security !== WifiSecurityType.Open && network.security !== WifiSecurityType.Owe;
    }

    function isEnterprise(network: var): bool {
        return [WifiSecurityType.Wpa2Eap, WifiSecurityType.WpaEap, WifiSecurityType.Wpa3SuiteB192, WifiSecurityType.DynamicWep, WifiSecurityType.Leap].includes(network.security);
    }

    function setWifi(on: bool): void {
        Networking.wifiEnabled = on;
    }

    function scan(on: bool): void {
        if (wifi)
            wifi.scannerEnabled = on;
    }

    // Returns false when a password has to be asked first.
    function connectTo(network: var): bool {
        lastError = "";
        if (network.known || !isSecure(network)) {
            if (network.known) {
                connecting = network.name;
                activating = network;
                activationStarted = false;
                network.connect();
            } else {
                join(network.name, "");
            }
            return true;
        }
        passwordFor = network.name;
        return false;
    }

    function settleActivation(network: var): void {
        if (!network || activating !== network)
            return;
        activating = null;
        if (connecting === network.name)
            connecting = "";
        if (network.connected)
            return;
        const reason = network.nmReason;
        if (reason === NMConnectionStateReason.NoSecrets || reason === NMConnectionStateReason.LoginFailed) {
            // The saved password no longer works (changed on the router): ask for the new one.
            lastError = "Le mot de passe enregistré est refusé : saisissez le nouveau.";
            passwordFor = network.name;
        } else if (reason !== NMConnectionStateReason.UserDisconnected) {
            const words = {};
            words[NMConnectionStateReason.ConnectTimeout] = "le réseau ne répond pas à temps.";
            words[NMConnectionStateReason.IpConfigInvalid] = "aucune adresse n'a été obtenue (DHCP).";
            words[NMConnectionStateReason.ServiceStartTimeout] = "le service n'a pas démarré à temps.";
            Toasts.error("Wi-Fi « " + network.name + " »", "Connexion impossible" + (words[reason] ? " : " + words[reason] : "."));
        }
    }

    function join(ssid: string, password: string): void {
        connecting = ssid;
        lastError = "";
        const command = password ? ["nmcli", "--ask", "device", "wifi", "connect", ssid] : ["nmcli", "device", "wifi", "connect", ssid];
        Cli.exec(command, result => {
            connecting = "";
            if (result.ok) {
                passwordFor = "";
            } else {
                lastError = /secrets|password|802-11-wireless-security/i.test(result.error) ? "Mot de passe refusé" : result.error.replace(/^Error: /, "") || "Connexion impossible";
                // Open networks have no form to show the reason in.
                if (passwordFor !== ssid)
                    Toasts.error("Wi-Fi « " + ssid + " »", lastError);
            }
        }, { key: "wifi", input: password ? password + "\n" : "" });
    }

    function setLink(device: string, up: bool): void {
        Cli.exec(["nmcli", "device", up ? "connect" : "disconnect", device], result => {
            if (!result.ok)
                Toasts.error("Réseau filaire", result.error);
        }, { key: "link-" + device });
    }

    function setNetworking(on: bool): void {
        Cli.exec(["nmcli", "networking", on ? "on" : "off"], result => {
            if (!result.ok)
                Toasts.error("Mode hors ligne", result.error);
            refresh();
        }, { key: "networking" });
    }

    function refresh(): void {
        settle.restart();
    }

    Timer {
        id: settle

        interval: 300
        running: true
        onTriggered: {
            Cli.exec(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"], result => {
                if (!result.ok)
                    return;
                root.links = result.text.trim().split("\n").filter(l => l).map(line => {
                    const f = line.replace(/\\:/g, "\u0001").split(":").map(s => s.replace(/\u0001/g, ":"));
                    return { device: f[0], type: f[1], state: f[2], connected: f[2].startsWith("connected"), connection: f[3] || "" };
                }).filter(l => l.type !== "loopback");
            });
            Cli.exec(["nmcli", "networking"], result => {
                if (result.ok)
                    root.networkingEnabled = result.text.trim() !== "disabled";
            });
        }
    }

    Connections {
        target: root.activating

        function onStateChangingChanged(): void {
            const network = root.activating;
            if (network.stateChanging) {
                root.activationStarted = true;
                return;
            }
            if (!root.activationStarted)
                return;
            // The reason may arrive just after the state: read it once both have settled.
            Qt.callLater(root.settleActivation, network);
        }
    }

    // NetworkManager may refuse at once, without any state change.
    Timer {
        running: root.activating !== null
        interval: 45000
        onTriggered: root.settleActivation(root.activating)
    }

    Process {
        command: ["nmcli", "monitor"]
        running: root.available
        stdout: SplitParser {
            onRead: root.refresh()
        }
    }
}
