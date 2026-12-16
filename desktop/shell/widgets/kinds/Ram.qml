import QtQuick
import qs.services
import qs.components

MetricTile {
    id: root

    icon: "ram"
    title: "Mémoire"
    note: SysInfo.swapUsed > 1e7 ? "échange " + Units.bytes(SysInfo.swapUsed) : ""
    ready: SysInfo.memTotal > 0
    missing: "Lecture…"
    value: Units.percent(SysInfo.mem)
    detail: Units.bytes(SysInfo.memUsed) + " sur " + Units.bytes(SysInfo.memTotal)
    history: SysInfo.memHistory

    Monitor {
        topics: ["mem"]
        active: root.live
    }
}
