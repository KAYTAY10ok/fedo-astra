pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../../controlcenter/parts"
import "../../controlcenter/parts/keys.js" as Keys

Step {
    id: root

    Group {
        title: "Vos choix"

        Repeater {
            model: [
                { icon: "palette", name: "Profil graphique", value: ShellState.profileName, step: 2 },
                { icon: "shield", name: "Protection", value: Security.known ? Security.levelName : "Inconnue", step: 3 },
                { icon: Net.icon, name: "Réseau", value: Net.online ? Net.label : "Non connecté", step: 4 },
                { icon: "key", name: "VPN", value: Security.vpns.length === 0 ? "Aucun" : Security.vpns.map(v => v.name).join(", "), step: 5 }
            ]

            SettingRow {
                id: row

                required property var modelData

                minimum: 46
                icon: modelData.icon
                title: modelData.name

                Txt {
                    color: Theme.fgDim
                    text: row.modelData.value
                }
            }
        }
    }

    Group {
        visible: root.hints.length > 0
        title: "À retenir"
        note: "Tous les raccourcis : Réglages, page Raccourcis."

        Repeater {
            model: root.hints

            SettingRow {
                id: hint

                required property var modelData

                minimum: 46
                title: modelData.name

                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5

                    Repeater {
                        model: hint.modelData.keys

                        KeyCap {
                            required property string modelData

                            text: modelData
                        }
                    }
                }
            }
        }
    }

    // Beginnings of the descriptions written in hypr/base/binds.lua. The keys themselves come from
    // the running session, so that they are right even when they have been changed.
    readonly property var essentials: ["Ouvrir un terminal", "Lanceur d'applications", "Centre de contrôle", "Vue d'ensemble", "Fermer la fenêtre", "Verrouiller", "Coupure d'urgence"]
    property var hints: []

    Component.onCompleted: {
        Security.loadVpns();
        if (!Hypr.available)
            return;
        Hypr.query("binds", data => {
            const rows = (Array.isArray(data) ? data : []).filter(b => b.description && !b.submap);
            hints = essentials.map(name => rows.find(b => b.description.startsWith(name))).filter((b, i, all) => b && all.indexOf(b) === i).map(b => ({ name: b.description, keys: Keys.of(b) }));
        });
    }
}
