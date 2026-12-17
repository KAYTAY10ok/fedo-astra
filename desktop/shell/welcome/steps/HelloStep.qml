import QtQuick
import qs.services
import qs.components

Item {
    id: root

    signal advance
    signal finish

    Column {
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 560)
        spacing: 0

        Logo {
            id: mark

            anchors.horizontalCenter: parent.horizontalCenter
            size: 132

            NumberAnimation on opacity {
                from: 0
                to: 1
                duration: Theme.slow * 2
            }
        }

        Item {
            width: 1
            height: 36
        }

        Txt {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            kind: "display"
            size: 38
            text: "Bienvenue" + (Brand.fullName ? ", " + Brand.fullName.split(" ")[0] : "")
        }

        Item {
            width: 1
            height: 14
        }

        Txt {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            kind: "dim"
            size: 15
            lineHeight: 1.35
            text: "Quelques choix pour vous approprier " + Brand.name + ". Aucun compte en ligne, rien n'est envoyé, et chaque étape peut être ignorée."
        }

        Item {
            width: 1
            height: 38
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 10

            Btn {
                size: 40
                kind: "ghost"
                text: "Passer"
                onClicked: root.finish()
            }

            Btn {
                size: 40
                kind: "primary"
                text: "Commencer"
                focus: true
                onClicked: root.advance()
            }
        }
    }

    Txt {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 26
        kind: "caption"
        color: Theme.muted
        text: "Un remix personnel de Fedora Linux, sans lien avec le projet Fedora."
    }
}
