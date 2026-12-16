pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var iconThemes: []
    property string iconTheme: ""
    property string iconError: ""

    title: "Polices et icônes"
    detail: "Choix parmi les polices et les thèmes installés sur cette machine."
    Component.onCompleted: {
        readIcons();
        // Icon themes are the directories with an index.theme that lists folders and is not hidden.
        Cli.exec(["sh", "-c", "for d in /usr/share/icons/* \"$HOME\"/.local/share/icons/* \"$HOME\"/.icons/*; do f=$d/index.theme; [ -f \"$f\" ] && grep -q '^Directories=.' \"$f\" && ! grep -qi '^Hidden=true' \"$f\" && echo \"${d##*/}\"; done; true"], result => iconThemes = [...new Set(result.text.split("\n").filter(l => l && l !== "hicolor"))].sort(), null);
    }

    function readIcons(): void {
        Cli.exec(["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"], result => {
            iconTheme = result.ok ? result.text.trim().replace(/^'|'$/g, "") : "";
            iconError = result.ok ? "" : result.error;
        }, null);
    }

    function setIcons(name: string): void {
        Cli.noctis(["theme", "set-icons", name], result => {
            if (result.ok)
                readIcons();
        }, { key: "icons", title: "Thème d'icônes non appliqué" });
    }

    function setFont(which: string, family: string): void {
        Prefs.set(which === "ui" ? "fontUi" : "fontMono", family);
        Cli.noctis(["theme", "set-fonts", "--" + which, family || "auto"], null, { title: "Police non appliquée aux applications" });
    }

    component FontRow: SettingRow {
        id: font

        property string which: "ui"
        property string family: ""
        readonly property bool custom: Prefs.get(which === "ui" ? "fontUi" : "fontMono") !== ""

        minimum: 64

        Txt {
            anchors.verticalCenter: parent.verticalCenter
            size: 15
            font.family: font.family
            text: font.family
        }

        IconButton {
            anchors.verticalCenter: parent.verticalCenter
            visible: font.custom
            size: 28
            icon: "rollback"
            tip: "Police d'origine"
            onClicked: root.setFont(font.which, "")
        }

        Btn {
            anchors.verticalCenter: parent.verticalCenter
            text: "Choisir"
            onClicked: fonts.pick(font.title, font.family, font.which === "mono", family => root.setFont(font.which, family))
        }
    }

    Group {
        title: "Polices"

        FontRow {
            title: "Interface"
            detail: "Menus, panneaux et applications"
            which: "ui"
            family: Theme.fontUi
        }

        FontRow {
            title: "Chasse fixe"
            detail: "Terminaux, chiffres et code"
            which: "mono"
            family: Theme.fontMono
        }
    }

    Group {
        title: "Icônes des applications"
        inset: 8
        note: root.iconError !== "" ? root.iconError : "L'interface de Noctis dessine ses propres icônes ; ce thème concerne les applications et les fichiers."

        Repeater {
            model: root.iconThemes

            ListRow {
                id: choice

                required property string modelData

                width: parent ? parent.width : 0
                implicitHeight: 40
                title: modelData
                selected: modelData === root.iconTheme
                onClicked: root.setIcons(modelData)

                Icon {
                    visible: choice.selected
                    name: "check"
                    size: 16
                }
            }
        }

        Txt {
            visible: root.iconThemes.length === 0
            padding: 10
            kind: "dim"
            text: "Aucun thème d'icônes trouvé."
        }
    }

    FontSheet {
        id: fonts
    }
}
