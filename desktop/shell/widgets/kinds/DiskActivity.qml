import QtQuick
import qs.services
import qs.components

MetricTile {
    id: root

    icon: "disk"
    title: "Disques"
    value: Units.rate(SysInfo.diskRead + SysInfo.diskWrite)
    detail: "Lecture " + Units.rate(SysInfo.diskRead) + " · Écriture " + Units.rate(SysInfo.diskWrite)
    history: SysInfo.diskReadHistory
    secondHistory: SysInfo.diskWriteHistory
    ceiling: 0
    floor: 1e6

    Monitor {
        topics: ["disk"]
        active: root.live
    }
}
