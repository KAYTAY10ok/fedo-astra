import QtQuick
import qs.services
import qs.components

BarPill {
    id: root

    name: "Connexions, son et batterie"
    gap: 0
    sidePadding: capsule ? 4 : 2

    BarIcon {
        icon: Net.icon
        tip: "Réseau : " + Net.label
        popup: "network"
        tint: Net.online ? Theme.fg : Theme.fgDim
    }

    BarIcon {
        visible: Bt.available
        icon: Bt.icon
        tip: Bt.connected.length > 0 ? "Bluetooth : " + Bt.connected.map(d => d.name).join(", ") : Bt.enabled ? "Bluetooth activé" : "Bluetooth désactivé"
        popup: "bluetooth"
        tint: Bt.enabled ? Theme.fg : Theme.fgDim
    }

    BarIcon {
        visible: Audio.available
        icon: Audio.icon
        label: Units.percent(Audio.volume)
        tip: Audio.label(Audio.sink)
        popup: "audio"
        tint: Audio.muted ? Theme.fgDim : Theme.fg
        onWheeled: delta => Audio.step(delta > 0 ? 0.05 : -0.05)
        onSecondaryClicked: Audio.toggleMute(Audio.sink)
    }

    BarIcon {
        visible: Battery.present
        label: Units.percent(Battery.level)
        tip: Battery.statusText
        popup: "battery"
        tint: Battery.low ? Theme.danger : Theme.fg

        BatteryGlyph {}
    }
}
