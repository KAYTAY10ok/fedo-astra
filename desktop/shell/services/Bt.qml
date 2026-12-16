pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Bluetooth

Singleton {
    id: root

    readonly property var adapter: Bluetooth.defaultAdapter
    readonly property bool available: adapter !== null
    readonly property bool enabled: available && adapter.enabled
    readonly property bool blocked: available && adapter.state === BluetoothAdapterState.Blocked
    readonly property var devices: available ? Bluetooth.devices.values.filter(d => d.adapter === adapter).sort((a, b) => Number(b.connected) - Number(a.connected) || Number(b.paired) - Number(a.paired) || a.name.localeCompare(b.name)) : []
    readonly property var connected: devices.filter(d => d.connected)
    readonly property string icon: !enabled ? "bluetooth-off" : connected.length > 0 ? "bluetooth-on" : "bluetooth"

    function setEnabled(on: bool): void {
        if (available)
            adapter.enabled = on;
    }

    function scan(on: bool): void {
        if (enabled && adapter.discovering !== on)
            adapter.discovering = on;
    }

    function deviceIcon(device: var): string {
        const kind = device.icon || "";
        if (/audio|head/.test(kind))
            return "headphones";
        if (/phone/.test(kind))
            return "phone";
        if (/keyboard/.test(kind))
            return "keyboard";
        if (/mouse|pointing/.test(kind))
            return "mouse";
        if (/gaming/.test(kind))
            return "gamepad";
        return "bluetooth";
    }

    function toggle(device: var): void {
        if (device.connected)
            device.disconnect();
        else if (device.paired)
            device.connect();
        else
            device.pair();
    }
}
