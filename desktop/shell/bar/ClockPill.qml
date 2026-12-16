import QtQuick
import Quickshell
import qs.services
import qs.components

BarPill {
    id: root

    readonly property bool seconds: Prefs.get("barSeconds")

    name: "Tableau de bord"
    interactive: true
    active: Ui.active === "dashboard" && Ui.screen === QsWindow.window?.screen
    gap: 9
    sidePadding: capsule ? 16 : 10
    onClicked: Ui.toggle("dashboard", QsWindow.window.screen, centerX())

    SecondHand {
        active: root.seconds
    }

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        text: Clock.shortDate
        color: Theme.fgDim
        font.weight: Font.Medium
    }

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        text: Clock.time + (root.seconds ? ":" + Clock.seconds : "")
        font.weight: Font.DemiBold
    }
}
