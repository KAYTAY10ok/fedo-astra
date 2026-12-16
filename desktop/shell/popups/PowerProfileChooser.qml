import QtQuick
import qs.services
import qs.components

Column {
    id: root

    spacing: 8
    Component.onCompleted: Battery.probeProfiles()

    Txt {
        kind: "label"
        text: "Mode d'alimentation"
    }

    Segmented {
        visible: Battery.profilesAvailable
        width: parent.width
        stretch: true
        options: Battery.profiles
        value: Battery.profile
        onChosen: id => Battery.setProfile(id)
    }

    Txt {
        visible: !Battery.profilesAvailable
        width: parent.width
        wrapMode: Text.Wrap
        kind: "caption"
        text: "Le service tuned-ppd n'est pas actif : les modes d'alimentation ne sont pas disponibles."
    }
}
