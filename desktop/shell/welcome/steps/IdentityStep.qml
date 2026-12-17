import QtQuick
import qs.services
import qs.components
import "../../controlcenter/parts"

Step {
    Group {
        title: "Votre photo"
        inset: 20

        AvatarChooser {
            width: parent.width
            detail: "Choisissez l'une des images fournies ou la vôtre. Elle reste sur cette machine."
        }
    }

    Group {
        title: "Ce système"
        note: "Le changement de nom demande le mot de passe d'un administrateur."

        NameRow {}
    }
}
