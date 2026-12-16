import QtQuick
import qs.services
import qs.components

MetricTile {
    id: root

    readonly property var gpu: SysInfo.gpu

    icon: "gpu"
    title: gpu && gpu.name && width > 220 ? gpu.name : "Carte graphique"
    note: gpu && gpu.temp !== null ? Math.round(gpu.temp) + "°" : ""
    ready: gpu !== null && gpu.usage !== null
    missing: gpu === null ? "La carte graphique n'expose pas de compteurs." : "L'utilisation n'est pas mesurable sur cette carte."
    value: ready ? Units.percent(gpu.usage) : ""
    detail: gpu ? [gpu.clock ? Math.round(gpu.clock) + " MHz" : "", gpu.power ? Math.round(gpu.power) + " W" : ""].filter(t => t).join(" · ") : ""
    history: SysInfo.gpuHistory

    Monitor {
        topics: ["gpu"]
        active: root.live
    }
}
