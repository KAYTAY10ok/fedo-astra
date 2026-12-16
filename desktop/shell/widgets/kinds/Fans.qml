import QtQuick
import qs.services
import qs.components

SensorTile {
    id: root

    icon: "fan"
    title: "Ventilateurs"
    missing: "Aucun ventilateur mesurable."
    rows: SysInfo.fans.map(f => ({ name: f.name, text: f.value > 0 ? Math.round(f.value) + " tr/min" : "à l'arrêt" }))

    Monitor {
        topics: ["fan"]
        active: root.live
    }
}
