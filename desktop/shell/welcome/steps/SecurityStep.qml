import QtQuick
import qs.services
import qs.components
import qs.securitycenter
import "../../controlcenter/parts"

Step {
    Component.onCompleted: Security.refresh()

    Group {
        note: "Le niveau peut être changé à tout moment depuis l'icône de bouclier de la barre. Quitter le Verrouillage demande une authentification."
        inset: 12

        LevelChooser {
            width: parent.width
        }
    }
}
