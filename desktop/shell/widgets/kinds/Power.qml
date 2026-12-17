import QtQuick
import qs.services
import qs.components

SensorTile {
    id: root

    function watts(value: real): string {
        return value.toFixed(1).replace(".", ",") + " W";
    }

    icon: "bolt"
    title: "Consommation"
    missing: "Aucun capteur de puissance accessible sur cette machine."
    rows: [
        ...(Battery.present && Battery.watts > 0.05 ? [{ name: Battery.charging ? "Charge de la batterie" : "Décharge de la batterie", text: watts(Battery.watts) }] : []),
        // Batteries also show up as sensors, with the value of the first line.
        ...SysInfo.powers.filter(p => !/^BAT/.test(p.name)).map(p => ({ name: p.name, text: watts(p.value) })),
        ...(SysInfo.gpu && SysInfo.gpu.power ? [{ name: "Carte graphique", text: watts(SysInfo.gpu.power) }] : [])
    ]

    Monitor {
        topics: ["power", "gpu"]
        active: root.live
    }
}
