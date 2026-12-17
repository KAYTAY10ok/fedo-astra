pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property var boot: null
    property string error: ""
    property bool rebootNeeded: false
    readonly property bool busy: Cli.isBusy("boot")
    readonly property var names: ({ fedora: "Fedora", windows: "Windows", saved: "Dernier choix" })
    readonly property var modes: [
        { id: "cinematic", name: "Cinématique", icon: "motion", detail: "Menu illustré puis animation de démarrage jusqu'à l'écran de connexion." },
        { id: "performance", name: "Sobre", icon: "gauge", detail: "Menu simple et logo fixe : rien d'animé, rien d'attendu." }
    ]

    title: "Démarrage"
    detail: "Ce que l'on voit entre l'allumage et l'écran de connexion. Secure Boot et la saisie du mot de passe du disque ne sont pas concernés."
    Component.onCompleted: Cli.noctis(["boot", "status"], absorb, { key: "boot-status", silent: true })

    function absorb(result: var): void {
        if (result.ok) {
            boot = result.data;
            rebootNeeded = rebootNeeded || result.data.reboot_required === true;
        } else if (boot === null) {
            error = result.error;
        }
    }

    function change(args: var): void {
        Cli.noctis(["boot", ...args], absorb, { key: "boot", title: "Démarrage non modifié" });
    }

    Banner {
        visible: root.error !== ""
        width: parent.width
        kind: "danger"
        text: root.error
    }

    Banner {
        visible: root.rebootNeeded
        width: parent.width
        text: "Le changement sera visible au prochain démarrage."
    }

    Group {
        visible: root.boot !== null
        title: "Expérience de démarrage"
        note: root.busy ? "L'image de démarrage est reconstruite ; cela peut prendre une minute." : ""
        inset: 12

        Row {
            width: parent.width
            spacing: 12

            Repeater {
                model: root.modes

                Rectangle {
                    id: mode

                    required property var modelData
                    readonly property bool current: root.boot !== null && root.boot.mode === modelData.id

                    width: (parent.width - 12) / 2
                    height: 104
                    radius: Theme.radius
                    color: current ? Theme.cardActive : Theme.card
                    border.width: 1
                    border.color: current ? Theme.fgDim : Theme.line
                    opacity: root.busy && !current ? 0.5 : 1
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData.name
                    Accessible.checked: current
                    Keys.onReturnPressed: choose()

                    function choose(): void {
                        if (!current && !root.busy)
                            root.change(["mode", modelData.id]);
                    }

                    HoverFill {
                        area: area
                    }

                    Icon {
                        id: glyph

                        x: 16
                        y: 16
                        name: mode.modelData.icon
                        size: 20
                    }

                    Txt {
                        anchors.left: glyph.right
                        anchors.leftMargin: 10
                        anchors.verticalCenter: glyph.verticalCenter
                        font.weight: Font.DemiBold
                        text: mode.modelData.name
                    }

                    Txt {
                        x: 16
                        y: 48
                        width: parent.width - 32
                        wrapMode: Text.Wrap
                        kind: "caption"
                        lineHeight: 1.15
                        text: mode.modelData.detail
                    }

                    MouseArea {
                        id: area

                        anchors.fill: parent
                        enabled: !mode.current && !root.busy
                        hoverEnabled: true
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: mode.choose()
                    }
                }
            }
        }
    }

    Group {
        visible: root.boot !== null
        title: "Menu de démarrage"
        note: root.boot !== null && root.boot.configured === false ? "La configuration de GRUB n'a pas pu être lue : les valeurs affichées sont celles d'origine." : "Avec un délai nul, maintenez Échap ou Maj pendant l'allumage pour faire apparaître le menu."

        SettingRow {
            title: "Délai avant le démarrage automatique"

            Slide {
                id: delay

                anchors.verticalCenter: parent.verticalCenter
                width: 220
                enabled: !root.busy
                label: "Délai du menu"
                from: 0
                to: 30
                step: 1
                value: root.boot !== null && root.boot.timeout !== null && root.boot.timeout !== undefined ? root.boot.timeout : 5
                onCommitted: v => root.change(["menu", "--timeout", String(Math.round(v))])
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                width: 52
                horizontalAlignment: Text.AlignRight
                kind: "mono"
                text: Math.round(delay.shown) + " s"
            }
        }

        ChoiceRow {
            title: "Système démarré par défaut"
            enabled: !root.busy
            options: (root.boot !== null && Array.isArray(root.boot.entries) ? root.boot.entries : ["fedora"]).map(e => ({ id: e, name: root.names[e] || e }))
            value: root.boot !== null ? root.boot.default : ""
            onChosen: id => root.change(["menu", "--default", id])
        }
    }
}
