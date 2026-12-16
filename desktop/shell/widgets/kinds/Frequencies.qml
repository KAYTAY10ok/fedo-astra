import QtQuick
import qs.services
import qs.components

SensorTile {
    id: root

    function ghz(mhz: real): string {
        return (mhz / 1000).toFixed(2).replace(".", ",") + " GHz";
    }

    icon: "gauge"
    title: "Fréquences"
    note: SysInfo.cpuCores.length > 0 ? SysInfo.cpuCores.length + " fils" : ""
    missing: "Les fréquences ne sont pas exposées."
    rows: [
        { name: "Moyenne", mhz: SysInfo.cpuMhz },
        { name: "Cœur le plus rapide", mhz: SysInfo.cpuMhzMax },
        { name: "Carte graphique", mhz: SysInfo.gpu && SysInfo.gpu.clock ? SysInfo.gpu.clock : 0 }
    ].filter(r => r.mhz > 0).map(r => ({ name: r.name, text: ghz(r.mhz) }))

    Monitor {
        topics: ["freq", "cpu", "gpu"]
        active: root.live
    }
}
