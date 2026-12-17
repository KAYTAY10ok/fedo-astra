import QtQuick
import qs.services
import qs.components
import qs.popups
import "../../controlcenter/parts"

Step {
    Banner {
        visible: Net.online
        width: parent.width
        kind: "ok"
        text: "Connecté : " + Net.label + "."
    }

    Group {
        inset: 18

        NetworkPanel {
            width: parent.width
            limit: 12
        }
    }
}
