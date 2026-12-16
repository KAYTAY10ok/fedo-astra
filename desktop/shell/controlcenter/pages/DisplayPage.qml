pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var monitors: []
    property string error: ""

    title: "Écran"
    detail: "Luminosité et écrans connectés."
    Component.onCompleted: refresh()

    function refresh(): void {
        if (!Hypr.available) {
            error = "Hyprland n'est pas joignable : la liste des écrans n'est pas disponible.";
            return;
        }
        Hypr.query("monitors all", (data, result) => {
            monitors = Array.isArray(data) ? data : [];
            error = Array.isArray(data) ? "" : result.error || "Réponse illisible de hyprctl";
        });
    }

    actions: Btn {
        icon: "refresh"
        text: "Actualiser"
        onClicked: root.refresh()
    }

    Group {
        title: "Luminosité"

        SettingRow {
            icon: "sun"
            title: "Écran intégré"
            detail: Brightness.available ? "" : "Aucun rétroéclairage réglable : utilisez les touches de l'écran."

            Slide {
                anchors.verticalCenter: parent.verticalCenter
                visible: Brightness.available
                width: 260
                label: "Luminosité"
                from: 0.01
                step: 0.01
                value: Brightness.value
                onMoved: v => Brightness.set(v)
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                visible: Brightness.available
                width: 44
                horizontalAlignment: Text.AlignRight
                kind: "mono"
                text: Units.percent(Brightness.value)
            }
        }
    }

    Banner {
        visible: root.error !== ""
        width: parent.width
        kind: "warning"
        text: root.error
    }

    Group {
        visible: root.monitors.length > 0
        title: "Écrans connectés"
        note: "La résolution, l'échelle et la position se règlent dans votre fichier personnel, que Noctis ne modifie jamais."
        actions: Btn {
            size: 26
            kind: "ghost"
            icon: "edit"
            text: "Ouvrir user.lua"
            onClicked: Apps.edit(Paths.userLua)
        }

        Repeater {
            model: root.monitors

            SettingRow {
                id: screen

                required property var modelData

                icon: "display"
                title: (modelData.description || [modelData.make, modelData.model].filter(t => t).join(" ") || modelData.name)
                detail: [modelData.name, modelData.disabled ? "désactivé" : modelData.width + " × " + modelData.height, modelData.disabled ? "" : Math.round(modelData.refreshRate) + " Hz", modelData.disabled ? "" : "échelle " + Units.percent(modelData.scale), modelData.vrr ? "fréquence variable" : ""].filter(t => t).join(" · ")

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: screen.modelData.focused === true
                    kind: "caption"
                    text: "Actif"
                }
            }
        }
    }
}
