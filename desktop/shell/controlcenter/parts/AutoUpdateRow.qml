import QtQuick
import qs.services

// Automatic installation of security updates; hidden while the system does not report it.
SwitchRow {
    id: root

    property var report: null

    function refresh(): void {
        Cli.noctis(["update", "auto", "status"], result => report = result.ok && typeof result.data.auto === "boolean" ? result.data : null, { silent: true });
    }

    visible: report !== null
    title: "Installer automatiquement les correctifs de sécurité"
    detail: report && report.available === false ? "Le service dnf5-automatic n'est pas installé." : "En arrière-plan, sans redémarrage forcé."
    enabled: report !== null && report.available !== false && !Cli.isBusy("update-auto")
    checked: report !== null && report.auto === true
    onSwitched: on => Cli.noctis(["update", "auto", on ? "on" : "off"], () => refresh(), { key: "update-auto", title: "Mises à jour automatiques" })
    Component.onCompleted: refresh()
}
