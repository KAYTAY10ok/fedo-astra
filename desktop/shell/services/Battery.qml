pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Services.UPower

Singleton {
    id: root

    readonly property var device: UPower.displayDevice
    readonly property bool present: device !== null && device.ready && device.isPresent && device.type === UPowerDeviceType.Battery
    readonly property real level: present ? device.percentage : 0
    readonly property bool charging: present && (device.state === UPowerDeviceState.Charging || device.state === UPowerDeviceState.FullyCharged || device.state === UPowerDeviceState.PendingCharge)
    readonly property bool low: present && !charging && level < 0.15
    readonly property real watts: present ? Math.abs(device.changeRate) : 0
    readonly property real remaining: !present ? 0 : charging ? device.timeToFull : device.timeToEmpty
    readonly property string statusText: !present ? "" : device.state === UPowerDeviceState.FullyCharged ? "Chargée" : charging ? remaining > 0 ? "Pleine dans " + Units.duration(remaining) : "En charge" : remaining > 0 ? Units.duration(remaining) + " restantes" : "Sur batterie"

    // Served by tuned-ppd, or by power-profiles-daemon in the Lite edition: same D-Bus interface.
    readonly property var profiles: [
        { id: PowerProfile.PowerSaver, name: "Économie", icon: "leaf" },
        { id: PowerProfile.Balanced, name: "Équilibré", icon: "gauge" },
        { id: PowerProfile.Performance, name: "Performance", icon: "bolt" }
    ].filter(p => p.id !== PowerProfile.Performance || PowerProfiles.hasPerformanceProfile)
    readonly property int profile: PowerProfiles.profile
    property bool profilesAvailable: false

    // The binding silently reports "balanced" without a daemon, so ask the bus.
    function probeProfiles(): void {
        Cli.exec(["busctl", "--system", "get-property", "org.freedesktop.UPower.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles", "org.freedesktop.UPower.PowerProfiles", "ActiveProfile"], result => profilesAvailable = result.ok, null);
    }

    function setProfile(id: int): void {
        PowerProfiles.profile = id;
    }
}
