pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components
import "../lib/fuzzy.js" as Fuzzy
import "../lib/calc.js" as Calc

PanelWindow {
    id: root

    property bool up: false
    property int index: 0
    readonly property string mode: Ui.launcherMode
    readonly property string query: field.text

    readonly property var modes: [
        { id: "apps", name: "Applications", icon: "apps" },
        { id: "clipboard", name: "Presse-papiers", icon: "clipboard" },
        { id: "actions", name: "Actions", icon: "bolt" }
    ]

    readonly property var actions: [
        { title: "Réglages", detail: "Ouvrir le centre de contrôle", icon: "gear", run: () => Ui.openSettings("") },
        { title: "Fonds d'écran", detail: "Choisir un fond d'écran", icon: "image", run: () => Ui.open("wallpapers", null, -1) },
        { title: "Vue d'ensemble", detail: "Espaces de travail et fenêtres", icon: "overview", run: () => Ui.open("overview", null, -1) },
        { title: "Disposer les widgets", detail: "Mode édition du bureau", icon: "widgets", run: () => Ui.editDesktopWidgets() },
        { title: "Centre de sécurité", detail: "Niveau, VPN et connexions", icon: "shield", run: () => Ui.open("security", null, -1) },
        { title: "Couper toutes les communications", detail: "Réseau, Wi-Fi et Bluetooth", icon: "unplug", run: () => {
            Ui.open("security", null, -1);
            Security.cutAll();
        } },
        { title: Theme.dark ? "Passer en mode clair" : "Passer en mode sombre", detail: "Apparence", icon: "contrast", run: () => Cli.noctis(["theme", "set-scheme", Theme.dark ? "light" : "dark"], null, null) },
        { title: "Fond d'écran suivant", detail: "", icon: "next", run: () => Wallpapers.next() },
        { title: Notifs.dnd ? "Désactiver Ne pas déranger" : "Activer Ne pas déranger", detail: "Notifications", icon: "bell-off", run: () => Notifs.setDnd(!Notifs.dnd) },
        { title: "Rechercher des mises à jour", detail: "", icon: "download", run: () => {
            Ui.openSettings("updates");
            Updates.check();
        } },
        ...Profiles.list.map(p => ({ title: "Profil : " + p.name, detail: p.description, icon: "palette", run: () => Profiles.apply(p.id, null) })),
        ...Session.actions.map(a => ({ title: a.label, detail: "Session", icon: a.icon, run: () => a.confirm ? Ui.open("power", null, -1) : Session.run(a.id) }))
    ]

    // { kind, title, detail, icon | image, run }
    readonly property var results: {
        const text = query.trim();
        if (mode === "clipboard") {
            const hits = text === "" ? Clipboard.items : Clipboard.items.filter(i => Fuzzy.fold(i.text).includes(Fuzzy.fold(text)));
            return hits.slice(0, 60).map(i => ({ kind: "clip", title: i.text.replace(/\s+/g, " "), detail: i.detail, icon: i.image ? "image" : "clipboard", item: i, run: () => Clipboard.copy(i) }));
        }
        if (mode === "actions")
            return matchingActions(text, 0);
        const found = [];
        if (Calc.looksLikeMath(text)) {
            try {
                const value = Calc.format(Calc.evaluate(text));
                found.push({ kind: "calc", title: value, detail: text + " · Entrée pour copier", icon: "calculator", run: () => Quickshell.clipboardText = value.replace(/ /g, "") });
            } catch (e) {
                // Half-typed expressions are expected here; the row appears once they parse.
            }
        }
        found.push(...Apps.search(text).slice(0, 40).map(a => ({ kind: "app", title: a.name, detail: a.genericName || a.comment, image: Apps.icon(a.icon), run: () => Apps.launch(a) })));
        if (text.length > 1)
            found.push(...matchingActions(text, 3.5).slice(0, 4));
        return found;
    }

    function matchingActions(text: string, threshold: real): var {
        const scored = actions.map((a, i) => ({ action: a, rank: i, score: text === "" ? 1 : Math.max(Fuzzy.score(text, a.title) * 1.2, Fuzzy.score(text, a.detail)) }));
        return scored.filter(a => a.score > threshold).sort((a, b) => b.score - a.score || a.rank - b.rank).map(a => Object.assign({ kind: "action" }, a.action));
    }

    function activate(i: int): void {
        const entry = results[i];
        if (!entry)
            return;
        Ui.close();
        entry.run();
    }

    function cycle(step: int): void {
        const at = modes.findIndex(m => m.id === mode);
        Ui.launcherMode = modes[(at + step + modes.length) % modes.length].id;
    }

    onResultsChanged: index = 0
    onModeChanged: {
        field.text = "";
        if (mode === "clipboard")
            Clipboard.refresh();
    }

    PointerGuard {
        id: pointer
    }

    screen: Ui.screen
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-launcher"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    Component.onCompleted: {
        up = Qt.binding(() => Ui.active === "launcher");
        field.input.forceActiveFocus();
        if (mode === "clipboard")
            Clipboard.refresh();
        if (Profiles.list.length === 0)
            Profiles.refresh();
    }

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }

    MouseArea {
        anchors.fill: parent
        onPressed: Ui.close()
    }

    Rectangle {
        id: card

        width: Math.min(640, root.width - 40)
        height: 118 + (list.count > 0 ? Math.min(list.count, 7) * 54 + 8 : 130)
        anchors.horizontalCenter: parent.horizontalCenter
        // Anchored by its top edge so that the field does not move while results change.
        y: Math.round((root.height - 504) / 2)
        radius: Theme.radiusPanel
        color: Theme.panel
        border.width: 1
        border.color: Theme.line
        clip: true
        opacity: root.up ? 1 : 0
        scale: root.up ? 1 : 0.98

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.fast
            }
        }

        Behavior on scale {
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on height {
            NumberAnimation {
                duration: Theme.fast
                easing.type: Easing.OutCubic
            }
        }

        MouseArea {
            anchors.fill: parent
        }

        Field {
            id: field

            x: 12
            y: 9
            width: parent.width - 24
            height: 46
            icon: root.mode === "clipboard" ? "clipboard" : root.mode === "actions" ? "bolt" : "search"
            placeholder: root.mode === "clipboard" ? "Rechercher dans le presse-papiers" : root.mode === "actions" ? "Rechercher une action" : "Rechercher une application, calculer…"
            input.font.pixelSize: 16
            border.width: 0
            color: "transparent"
            onAccepted: root.activate(root.index)
            input.Keys.onPressed: event => {
                const ctrl = event.modifiers & Qt.ControlModifier;
                event.accepted = true;
                if (event.key === Qt.Key_Escape) {
                    Ui.close();
                } else if (event.key === Qt.Key_Down || (ctrl && (event.key === Qt.Key_N || event.key === Qt.Key_J))) {
                    root.index = Math.min(root.results.length - 1, root.index + 1);
                } else if (event.key === Qt.Key_Up || (ctrl && (event.key === Qt.Key_P || event.key === Qt.Key_K))) {
                    root.index = Math.max(0, root.index - 1);
                } else if (event.key === Qt.Key_PageDown) {
                    root.index = Math.min(root.results.length - 1, root.index + 7);
                } else if (event.key === Qt.Key_PageUp) {
                    root.index = Math.max(0, root.index - 7);
                } else if (event.key === Qt.Key_Tab) {
                    root.cycle(1);
                } else if (event.key === Qt.Key_Backtab) {
                    root.cycle(-1);
                } else if (event.key === Qt.Key_Delete && root.mode === "clipboard" && root.results[root.index]) {
                    Clipboard.remove(root.results[root.index].item);
                } else {
                    event.accepted = false;
                }
            }
        }

        Rectangle {
            y: 64
            width: parent.width
            height: 1
            color: Theme.line
        }

        ListView {
            id: list

            x: 8
            y: 72
            width: parent.width - 16
            height: parent.height - 72 - 46
            clip: true
            model: root.results
            currentIndex: root.index
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: Theme.fast
            highlightResizeDuration: 0
            highlight: Rectangle {
                radius: Theme.radius
                color: Theme.accent
            }
            delegate: Item {
                id: row

                required property var modelData
                required property int index
                readonly property bool current: index === root.index
                readonly property color ink: current ? Theme.accentFg : Theme.fg

                width: list.width
                height: 54
                Accessible.role: Accessible.ListItem
                Accessible.name: modelData.title

                AppIcon {
                    x: 10
                    anchors.verticalCenter: parent.verticalCenter
                    visible: row.modelData.kind === "app"
                    size: 34
                    source: row.modelData.image || ""
                    name: row.modelData.title
                }

                Icon {
                    x: 17
                    anchors.verticalCenter: parent.verticalCenter
                    visible: row.modelData.kind !== "app"
                    name: row.modelData.icon || "info"
                    size: 20
                    color: row.ink
                }

                Column {
                    x: 58
                    width: parent.width - 130
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Txt {
                        width: parent.width
                        size: row.modelData.kind === "calc" ? 18 : 14
                        font.weight: Font.Medium
                        color: row.ink
                        text: row.modelData.title
                    }

                    Txt {
                        width: parent.width
                        visible: text !== ""
                        kind: "caption"
                        color: row.current ? Theme.alpha(Theme.accentFg, 0.85) : Theme.fgDim
                        text: row.modelData.detail || ""
                    }
                }

                Txt {
                    anchors.right: parent.right
                    anchors.rightMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    visible: row.current
                    kind: "caption"
                    color: Theme.alpha(Theme.accentFg, 0.85)
                    text: "Entrée"
                }

                MouseArea {
                    id: rowArea

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onPositionChanged: mouse => {
                        if (pointer.moved(rowArea, mouse))
                            root.index = row.index;
                    }
                    onClicked: root.activate(row.index)
                }
            }
        }

        Empty {
            visible: list.count === 0
            anchors.horizontalCenter: parent.horizontalCenter
            y: 96
            icon: root.mode === "clipboard" ? "clipboard" : "search"
            text: root.mode === "clipboard" && !Clipboard.available ? "cliphist n'est pas installé" : root.mode === "clipboard" && root.query === "" ? "Le presse-papiers est vide" : "Aucun résultat"
        }

        Row {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 9
            x: 10
            spacing: 4

            Repeater {
                model: root.modes

                Rectangle {
                    id: tab

                    required property var modelData
                    readonly property bool current: modelData.id === root.mode

                    width: content.implicitWidth + 22
                    height: 28
                    radius: 14
                    color: current ? Theme.cardActive : "transparent"

                    HoverFill {
                        area: area
                    }

                    Row {
                        id: content

                        anchors.centerIn: parent
                        spacing: 7

                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: tab.modelData.icon
                            size: 14
                            color: tab.current ? Theme.fg : Theme.fgDim
                        }

                        Txt {
                            size: 12
                            color: tab.current ? Theme.fg : Theme.fgDim
                            text: tab.modelData.name
                        }
                    }

                    MouseArea {
                        id: area

                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            Ui.launcherMode = tab.modelData.id;
                            field.input.forceActiveFocus();
                        }
                    }
                }
            }
        }

        Btn {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 9
            anchors.right: parent.right
            anchors.rightMargin: 10
            visible: root.mode === "clipboard" && Clipboard.items.length > 0
            size: 28
            kind: "ghost"
            icon: "trash"
            text: "Vider"
            onClicked: Clipboard.wipe()
        }

        Txt {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 16
            anchors.right: parent.right
            anchors.rightMargin: 18
            visible: root.mode !== "clipboard"
            kind: "caption"
            color: Theme.muted
            text: "Tab change de mode"
        }
    }
}
