pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var binds: []
    property string error: ""
    readonly property var shown: binds.filter(b => (b.label + " " + b.keys.join(" ")).toLowerCase().includes(filter.text.trim().toLowerCase()))
    readonly property var names: ({
        "Return": "Entrée", "Space": "Espace", "Escape": "Échap", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓", "BackSpace": "Retour arrière",
        "Delete": "Suppr", "Print": "Impr. écran", "Prior": "Page préc.", "Next": "Page suiv.", "Tab": "Tab", "mouse:272": "Clic gauche", "mouse:273": "Clic droit",
        "mouse:274": "Clic central", "mouse_up": "Molette haut", "mouse_down": "Molette bas",
        "XF86AudioRaiseVolume": "Volume +", "XF86AudioLowerVolume": "Volume −", "XF86AudioMute": "Muet", "XF86AudioMicMute": "Micro", "XF86AudioPlay": "Lecture",
        "XF86AudioPause": "Pause", "XF86AudioNext": "Suivant", "XF86AudioPrev": "Précédent", "XF86MonBrightnessUp": "Luminosité +", "XF86MonBrightnessDown": "Luminosité −",
        "XF86PowerOff": "Bouton d'alimentation"
    })

    title: "Raccourcis"
    detail: "La liste vient de la session en cours, vos raccourcis personnels compris."
    Component.onCompleted: refresh()

    function keysOf(bind: var): var {
        const keys = [];
        if (bind.modmask & 64)
            keys.push("Super");
        if (bind.modmask & 4)
            keys.push("Ctrl");
        if (bind.modmask & 8)
            keys.push("Alt");
        if (bind.modmask & 1)
            keys.push("Maj");
        const key = bind.key || (bind.keycode ? "code " + bind.keycode : "");
        keys.push(names[key] || names[key.charAt(0).toUpperCase() + key.slice(1).toLowerCase()] || (key.length === 1 ? key.toUpperCase() : key));
        return keys.filter(k => k);
    }

    function refresh(): void {
        if (!Hypr.available) {
            error = "Hyprland n'est pas joignable : les raccourcis ne peuvent pas être lus.";
            return;
        }
        Hypr.query("binds", (data, result) => {
            error = Array.isArray(data) ? "" : result.error || "Réponse illisible de hyprctl";
            binds = (Array.isArray(data) ? data : []).map(b => ({
                keys: keysOf(b),
                label: b.description || [b.dispatcher, b.arg].filter(t => t && t !== "__lua").join(" ") || "Action sans description",
                submap: b.submap || "",
                documented: Boolean(b.description)
            })).sort((a, b) => Number(b.documented) - Number(a.documented) || a.label.localeCompare(b.label));
        });
    }

    actions: [
        Btn {
            icon: "refresh"
            text: "Actualiser"
            onClicked: root.refresh()
        },
        Btn {
            icon: "edit"
            text: "Ajouter dans user.lua"
            onClicked: Apps.edit(Paths.userLua)
        }
    ]

    Banner {
        visible: root.error !== ""
        width: parent.width
        kind: "warning"
        text: root.error
    }

    Field {
        id: filter

        visible: root.binds.length > 0
        width: parent.width
        icon: "search"
        placeholder: "Filtrer par action ou par touche"
    }

    Group {
        visible: root.shown.length > 0
        note: "Un raccourci se change dans ~/.config/hypr/user.lua, chargé en dernier et jamais modifié par Noctis."

        Repeater {
            model: root.shown

            SettingRow {
                id: bind

                required property var modelData

                minimum: 42
                title: modelData.label
                detail: modelData.submap !== "" ? "Mode « " + modelData.submap + " »" : ""

                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5

                    Repeater {
                        model: bind.modelData.keys

                        Rectangle {
                            required property string modelData

                            width: Math.max(26, cap.implicitWidth + 16)
                            height: 24
                            radius: 6
                            color: Theme.cardHover
                            border.width: 1
                            border.color: Theme.lineStrong

                            Txt {
                                id: cap

                                anchors.centerIn: parent
                                size: 11
                                font.weight: Font.Medium
                                text: parent.modelData
                            }
                        }
                    }
                }
            }
        }
    }

    Txt {
        visible: root.binds.length > 0 && root.shown.length === 0
        kind: "dim"
        text: "Aucun raccourci ne correspond."
    }
}
