import QtQuick
import qs.services
import qs.components

SensorTile {
    id: root

    icon: "disk"
    title: "Stockage"
    missing: "Lecture des volumes…"
    rows: SysInfo.mounts.map(m => ({ name: m.target === "/" ? "Système" : m.target, text: root.width > 260 ? Units.bytes(m.size - m.used) + " libres" : Units.percent(m.used / m.size), ratio: m.used / m.size }))

    Monitor {
        topics: ["storage"]
        active: root.live
    }
}
