pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    title: "Identité"
    detail: "Le nom et le logo de ce système, et votre photo. Fedora reste Fedora : ses fichiers d'identité ne sont pas modifiés."

    actions: Btn {
        icon: "refresh"
        text: "Revoir l'assistant"
        onClicked: {
            Ui.settingsOpen = false;
            Ui.welcomeOpen = true;
        }
    }

    function setLogo(source: string): void {
        Cli.noctis(["brand", "set-logo", source], result => {
            if (result.ok)
                Toasts.success("Logo enregistré", "");
        }, { key: "brand", title: "Logo non modifié" });
    }

    Group {
        title: "Votre photo"
        inset: 20

        AvatarChooser {
            width: parent.width
            detail: "Affichée sur l'écran de connexion, l'écran de verrouillage et dans le menu."
        }
    }

    Group {
        title: "Système"
        note: "Le nom de la commande « noctis » ne change pas."

        NameRow {}

        SettingRow {
            minimum: 76
            title: "Logo"
            detail: "Image SVG, teintée selon le thème."

            Logo {
                anchors.verticalCenter: parent.verticalCenter
                size: 44
            }

            Btn {
                anchors.verticalCenter: parent.verticalCenter
                icon: "image"
                text: "Choisir"
                busy: Cli.isBusy("brand")
                onClicked: picker.pick("Choisir un logo", ["svg"], path => root.setLogo(path))
            }

            Btn {
                anchors.verticalCenter: parent.verticalCenter
                kind: "ghost"
                text: "Logo d'origine"
                enabled: !Cli.isBusy("brand")
                onClicked: root.setLogo("default")
            }
        }
    }

    FilePicker {
        id: picker
    }
}
