import QtQuick
import Quickshell
import qs.services
import qs.components
import qs.popups
import "../parts"

Page {
    title: "Son"
    detail: "Sorties, entrées et volume de chaque application."

    actions: Btn {
        icon: "sliders"
        text: "Mélangeur complet"
        onClicked: Quickshell.execDetached(["pavucontrol"])
    }

    Group {
        inset: 18

        AudioPanel {
            width: parent.width
        }
    }

    Group {
        title: "Options"

        SwitchRow {
            title: "Autoriser un volume supérieur à 100 %"
            detail: "Amplifie jusqu'à 150 %. Le son peut saturer et abîmer de petits haut-parleurs."
            checked: Prefs.get("maxVolume") > 1
            onSwitched: on => {
                Prefs.set("maxVolume", on ? 1.5 : 1.0);
                if (!on && Audio.volume > 1)
                    Audio.setVolume(Audio.sink, 1);
            }
        }
    }
}
