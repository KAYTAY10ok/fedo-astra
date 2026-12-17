pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property string own: ""
    property string ownError: ""
    property string shipped: ""
    property string which: "own"
    property var errors: []

    title: "Règles de fenêtres"
    detail: "Les règles fournies couvrent les cas courants. Les vôtres s'écrivent dans un fichier personnel, chargé en dernier et jamais modifié par Noctis."
    Component.onCompleted: read()

    function read(): void {
        Files.read(Paths.userLua, (text, error) => {
            own = text || "";
            ownError = text === null ? error : "";
        });
        Files.read(Paths.share + "/hypr/base/rules.lua", text => shipped = text || "");
        if (Hypr.available)
            Hypr.query("configerrors", data => errors = (Array.isArray(data) ? data : []).filter(e => e));
    }

    actions: [
        Btn {
            icon: "refresh"
            text: "Relire"
            onClicked: root.read()
        },
        Btn {
            kind: "primary"
            icon: "edit"
            text: "Ouvrir user.lua"
            onClicked: Apps.edit(Paths.userLua)
        }
    ]

    Banner {
        visible: root.errors.length > 0
        width: parent.width
        kind: "danger"
        text: "Hyprland signale : " + root.errors.join("\n")
    }

    Segmented {
        options: [{ id: "own", name: "Votre fichier" }, { id: "shipped", name: "Règles fournies" }]
        value: root.which
        onChosen: id => root.which = id
    }

    Rectangle {
        width: parent.width
        height: Math.max(120, code.height + 32)
        radius: Theme.radiusCard
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        TextEdit {
            id: code

            x: 18
            y: 16
            width: parent.width - 36
            readOnly: true
            selectByMouse: true
            wrapMode: TextEdit.Wrap
            color: Theme.fg
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentFg
            renderType: Text.NativeRendering
            font.family: Theme.fontMono
            font.pixelSize: 12
            textFormat: TextEdit.PlainText
            text: root.which === "own" ? root.own.replace(/\s+$/, "") : root.shipped.replace(/\s+$/, "")
        }

        Empty {
            anchors.centerIn: parent
            visible: code.text === ""
            icon: "file"
            text: root.which === "own" ? "Aucune règle personnelle pour l'instant" : "Fichier de règles introuvable"
            detail: root.which === "own" ? root.ownError : ""
        }
    }

    Group {
        title: "Exemple"
        inset: 16
        note: "La classe d'une fenêtre s'affiche avec : hyprctl clients"

        Txt {
            width: parent.width
            kind: "mono"
            wrapMode: Text.Wrap
            lineHeight: 1.3
            text: "hl.window_rule({\n  name = \"calculatrice\",\n  match = { class = \"^org\\\\.kde\\\\.kcalc$\" },\n  float = true, size = \"420 560\",\n})"
        }
    }
}
