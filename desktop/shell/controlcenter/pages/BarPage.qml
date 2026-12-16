import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    readonly property bool shownBar: Editor.value("shell.bar.enabled", true) === true

    title: "Barre"
    detail: "La barre porte l'indicateur de sécurité : masquée, elle revient quand le pointeur touche le bord de l'écran."

    Group {
        title: "Aspect"

        SwitchRow {
            title: "Afficher la barre"
            path: "shell.bar.enabled"
            fallback: true
        }

        ChoiceRow {
            enabled: root.shownBar
            title: "Style"
            path: "shell.bar.style"
            fallback: "floating"
            options: [{ id: "floating", name: "Flottante" }, { id: "fixed", name: "Pleine largeur" }, { id: "minimal", name: "Minimale" }]
        }

        ChoiceRow {
            enabled: root.shownBar
            title: "Position"
            path: "shell.bar.position"
            fallback: "top"
            options: [{ id: "top", name: "En haut" }, { id: "bottom", name: "En bas" }]
        }

        SwitchRow {
            enabled: root.shownBar
            title: "Masquer automatiquement"
            path: "shell.bar.autohide"
        }
    }

    Group {
        title: "Contenu"

        ChoiceRow {
            title: "Au centre"
            options: [{ id: "clock", name: "Horloge" }, { id: "workspaces", name: "Espaces" }]
            value: Prefs.get("barCenter") || ShellState.bar.center
            onChosen: id => Prefs.set("barCenter", id)
        }

        SwitchRow {
            title: "Titre de la fenêtre active"
            checked: Prefs.get("barTitle")
            onSwitched: on => Prefs.set("barTitle", on)
        }

        SwitchRow {
            title: "Morceau en cours de lecture"
            checked: Prefs.get("barMedia")
            onSwitched: on => Prefs.set("barMedia", on)
        }

        SwitchRow {
            title: "Secondes dans l'horloge"
            checked: Prefs.get("barSeconds")
            onSwitched: on => Prefs.set("barSeconds", on)
        }
    }
}
