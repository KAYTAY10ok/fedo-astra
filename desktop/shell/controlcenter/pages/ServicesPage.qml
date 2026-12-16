pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property string scope: "system"
    property string state: "running"
    property var units: []
    property string error: ""
    readonly property int failed: units.filter(u => u.active === "failed").length
    readonly property var shown: units.filter(u => (state === "all" || (state === "failed" ? u.active === "failed" : u.sub === "running")) && (u.unit + " " + u.description).toLowerCase().includes(filter.text.trim().toLowerCase()))

    title: "Services système"
    detail: "Liste en lecture seule, telle que systemd la rapporte. Pour agir sur un service, utilisez systemctl dans un terminal."
    Component.onCompleted: refresh()
    onScopeChanged: refresh()

    function refresh(): void {
        Cli.exec(["systemctl", ...(scope === "user" ? ["--user"] : []), "list-units", "--type=service", "--all", "--output=json", "--no-pager"], result => {
            let data = null;
            try {
                data = JSON.parse(result.text);
            } catch (e) {
                data = null;
            }
            error = data ? "" : result.error || "Réponse illisible de systemctl";
            units = (data || []).filter(u => u.load === "loaded").sort((a, b) => Number(b.active === "failed") - Number(a.active === "failed") || a.unit.localeCompare(b.unit));
            if (failed === 0 && state === "failed")
                state = "running";
        }, { key: "services" });
    }

    actions: Btn {
        icon: "refresh"
        text: "Actualiser"
        busy: Cli.isBusy("services")
        onClicked: root.refresh()
    }

    Banner {
        visible: root.error !== ""
        width: parent.width
        kind: "danger"
        text: root.error
    }

    Banner {
        visible: root.error === "" && root.units.length > 0
        width: parent.width
        kind: root.failed > 0 ? "warning" : "ok"
        text: root.failed === 0 ? "Aucun service en échec." : root.failed === 1 ? "Un service est en échec. Son journal : journalctl -b -u " + root.units[0].unit : root.failed + " services sont en échec. Le journal d'un service : journalctl -b -u <nom>"
    }

    Flow {
        width: parent.width
        spacing: 10

        Segmented {
            options: [{ id: "system", name: "Système" }, { id: "user", name: "Session" }]
            value: root.scope
            onChosen: id => root.scope = id
        }

        Segmented {
            options: [{ id: "running", name: "En marche" }, { id: "failed", name: "En échec" }, { id: "all", name: "Tous" }]
            value: root.state
            onChosen: id => root.state = id
        }

        Field {
            id: filter

            width: 230
            implicitHeight: 32
            icon: "search"
            placeholder: "Filtrer"
        }
    }

    Group {
        visible: root.shown.length > 0

        Repeater {
            model: root.shown

            SettingRow {
                id: unit

                required property var modelData

                minimum: 48
                title: modelData.description || modelData.unit
                detail: modelData.unit

                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 8
                    height: 8
                    radius: 4
                    color: unit.modelData.active === "failed" ? Theme.danger : unit.modelData.active === "active" ? Theme.ok : Theme.muted
                }

                Txt {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 74
                    kind: "caption"
                    text: ({ running: "en marche", exited: "terminé", failed: "en échec", dead: "arrêté", "auto-restart": "redémarre" })[unit.modelData.sub] || unit.modelData.sub
                }
            }
        }
    }

    Txt {
        visible: root.shown.length === 0 && root.error === "" && !Cli.isBusy("services")
        kind: "dim"
        text: "Aucun service ne correspond."
    }
}
