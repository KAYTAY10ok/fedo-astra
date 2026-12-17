pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"
import "../parts/keys.js" as Keys

Page {
    id: root

    property var binds: []
    property string error: ""
    readonly property var shown: binds.filter(b => (b.label + " " + b.keys.join(" ")).toLowerCase().includes(filter.text.trim().toLowerCase()))

    title: "Raccourcis"
    detail: "La liste vient de la session en cours, vos raccourcis personnels compris."
    Component.onCompleted: refresh()

    function refresh(): void {
        if (!Hypr.available) {
            error = "Hyprland n'est pas joignable : les raccourcis ne peuvent pas être lus.";
            return;
        }
        Hypr.query("binds", (data, result) => {
            error = Array.isArray(data) ? "" : result.error || "Réponse illisible de hyprctl";
            binds = (Array.isArray(data) ? data : []).map(b => ({
                keys: Keys.of(b),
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

                        KeyCap {
                            required property string modelData

                            text: modelData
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
