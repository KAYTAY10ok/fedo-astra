import QtQuick
import qs.services
import qs.components

MetricTile {
    id: root

    icon: "cpu"
    title: "Processeur"
    note: SysInfo.cpuTemp ? Math.round(SysInfo.cpuTemp.value) + "°" : ""
    value: Units.percent(SysInfo.cpu)
    detail: "Charge " + SysInfo.loadAverage.map(v => v.toFixed(2).replace(".", ",")).join("  ")
    history: SysInfo.cpuHistory

    Monitor {
        topics: ["cpu", "temp"]
        active: root.live
    }
}
