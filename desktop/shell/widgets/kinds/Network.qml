import QtQuick
import qs.services
import qs.components

MetricTile {
    id: root

    icon: Net.icon
    title: Net.label
    value: Units.rate(SysInfo.netDown)
    detail: "Envoi " + Units.rate(SysInfo.netUp)
    history: SysInfo.netDownHistory
    secondHistory: SysInfo.netUpHistory
    ceiling: 0
    floor: 1e5

    Monitor {
        topics: ["net"]
        active: root.live
    }
}
