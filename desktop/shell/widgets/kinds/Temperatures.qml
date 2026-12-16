import QtQuick
import qs.services
import qs.components

SensorTile {
    id: root

    icon: "thermometer"
    title: "Températures"
    missing: "Aucune sonde de température (machine virtuelle ou pilote absent)."
    rows: SysInfo.temps.map(t => ({ name: t.name, text: Math.round(t.value) + " °C", ratio: t.value / 105 }))

    Monitor {
        topics: ["temp"]
        active: root.live
    }
}
