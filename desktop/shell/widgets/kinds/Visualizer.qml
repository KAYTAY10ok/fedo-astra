import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    readonly property bool flat: Cava.levels.length === 0

    inset: 14

    Spectrum {
        id: bars

        anchors.fill: parent
        mirrored: root.option("mirrored") === true
        // cava itself only runs while sound is playing; see services/Cava.qml.
        active: root.live
        opacity: root.flat ? 0.35 : 1

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.slow
            }
        }
    }

    Txt {
        anchors.centerIn: parent
        visible: Cava.missing
        kind: "caption"
        text: "cava est introuvable ou a refusé de démarrer."
    }
}
