pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Bottom carousel with slanted thumbnails, colour filters and drag-and-drop import.
PanelWindow {
    id: root

    property bool up: false
    property string type: "all"
    property string bucket: ""
    property string monitor: ""
    property bool touched: false
    readonly property var dots: [
        { id: "rouge", color: "#d9534f" }, { id: "orange", color: "#e08a3c" }, { id: "jaune", color: "#e3c44f" }, { id: "vert", color: "#5fa869" },
        { id: "bleu", color: "#4f86c6" }, { id: "violet", color: "#8d63b8" }, { id: "gris", color: "#77777d" }, { id: "clair", color: "#e9e9ec" }
    ]
    readonly property var shown: Wallpapers.list.filter(w => (type === "all" || (type === "video") === w.video) && (bucket === "" || Wallpapers.buckets[w.path] === bucket))
    readonly property var present: new Set(Object.values(Wallpapers.buckets))

    function focusCurrent(): void {
        const at = shown.findIndex(w => w.path === Wallpapers.current);
        list.currentIndex = Math.max(0, at);
        list.positionViewAtIndex(list.currentIndex, ListView.Center);
    }

    function choose(i: int): void {
        if (shown[i])
            Wallpapers.apply(shown[i].path, monitor);
    }

    screen: Ui.screen
    color: "transparent"
    implicitHeight: 330
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-wallpapers"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    Component.onCompleted: {
        Wallpapers.load();
        up = Qt.binding(() => Ui.active === "wallpapers");
    }

    anchors {
        bottom: true
        left: true
        right: true
    }

    Connections {
        target: Wallpapers

        function onListChanged(): void {
            root.focusCurrent();
        }

        // The status answer, which names the current wallpaper, arrives after the list.
        function onCurrentChanged(): void {
            if (!root.touched)
                root.focusCurrent();
        }
    }

    Item {
        width: parent.width
        height: parent.height
        y: root.up ? 0 : 60
        opacity: root.up ? 1 : 0

        Behavior on y {
            NumberAnimation {
                duration: Theme.slow
                easing.type: Easing.OutCubic
            }
        }

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.normal
            }
        }

        Rectangle {
            id: toolbar

            anchors.horizontalCenter: parent.horizontalCenter
            y: 14
            width: tools.implicitWidth + 20
            height: 46
            radius: 23
            color: Theme.panel
            border.width: 1
            border.color: Theme.line

            Row {
                id: tools

                anchors.centerIn: parent
                spacing: 10

                Segmented {
                    anchors.verticalCenter: parent.verticalCenter
                    options: [{ id: "all", name: "Tous" }, { id: "image", name: "Images" }, { id: "video", name: "Animés" }]
                    value: root.type
                    onChosen: id => root.type = id
                }

                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 5

                    Repeater {
                        model: root.dots.filter(d => root.present.has(d.id))

                        Rectangle {
                            id: dot

                            required property var modelData
                            readonly property bool current: root.bucket === modelData.id

                            width: 24
                            height: 24
                            radius: 12
                            color: "transparent"
                            border.width: current ? 2 : 0
                            border.color: Theme.fg
                            Accessible.role: Accessible.Button
                            Accessible.name: "Couleur " + modelData.id

                            Rectangle {
                                anchors.centerIn: parent
                                width: 16
                                height: 16
                                radius: 8
                                color: dot.modelData.color
                                border.width: 1
                                border.color: Theme.line
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.bucket = dot.current ? "" : dot.modelData.id
                            }
                        }
                    }
                }

                Segmented {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: Quickshell.screens.length > 1
                    options: [{ id: "", name: "Tous les écrans" }, ...Quickshell.screens.map(s => ({ id: s.name, name: s.name }))]
                    value: root.monitor
                    onChosen: id => root.monitor = id
                }

                Segmented {
                    anchors.verticalCenter: parent.verticalCenter
                    options: [{ id: "dark", name: "", icon: "moon" }, { id: "light", name: "", icon: "sun" }]
                    value: Theme.scheme
                    onChosen: id => Cli.noctis(["theme", "set-scheme", id], null, { key: "scheme", title: "Apparence" })
                }

                Btn {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 32
                    kind: Prefs.get("wallpaperAutoColors") ? "primary" : "normal"
                    icon: "palette"
                    text: "Couleurs assorties"
                    onClicked: {
                        const on = !Prefs.get("wallpaperAutoColors");
                        Prefs.set("wallpaperAutoColors", on);
                        if (on && Wallpapers.current)
                            Cli.noctis(["theme", "from-wallpaper", Wallpapers.current], null, { title: "Couleurs du fond d'écran" });
                    }
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: Wallpapers.currentType === "video"
                    icon: Wallpapers.paused ? "play" : "pause"
                    tip: Wallpapers.paused ? "Reprendre l'animation" : "Suspendre l'animation"
                    onClicked: Wallpapers.setPaused(!Wallpapers.paused)
                }

                IconButton {
                    anchors.verticalCenter: parent.verticalCenter
                    icon: "close"
                    tip: "Fermer"
                    onClicked: Ui.close()
                }
            }
        }

        ListView {
            id: list

            y: 78
            width: parent.width
            height: 200
            orientation: ListView.Horizontal
            spacing: -14
            model: root.shown
            focus: true
            preferredHighlightBegin: width / 2 - 170
            preferredHighlightEnd: width / 2 + 170
            highlightRangeMode: ListView.ApplyRange
            highlightMoveDuration: Theme.normal
            onMovementStarted: root.touched = true
            cacheBuffer: 1200
            Keys.onEscapePressed: Ui.close()
            Keys.onReturnPressed: root.choose(currentIndex)
            Keys.onTabPressed: root.type = root.type === "all" ? "image" : root.type === "image" ? "video" : "all"
            header: Item {
                width: Math.max(0, (list.width - list.count * 180) / 2)
                height: 1
            }
            delegate: WallpaperThumb {
                current: ListView.isCurrentItem
                applied: modelData.path === Wallpapers.current
                onPicked: {
                    if (current || index === list.currentIndex)
                        root.choose(index);
                    list.currentIndex = index;
                }
            }

            WheelHandler {
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: event => event.angleDelta.y > 0 ? list.decrementCurrentIndex() : list.incrementCurrentIndex()
            }
        }

        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 288
            width: hint.implicitWidth + 28
            height: 28
            radius: 14
            color: Theme.panel

            Txt {
                id: hint

                anchors.centerIn: parent
                kind: "caption"
                text: drop.containsDrag ? "Déposez pour ajouter ce fond d'écran" : Cli.isBusy("wallpaper-set") ? "Application…" : root.shown.length === 0 ? (Wallpapers.loading ? "Chargement…" : Wallpapers.error || "Aucun fond d'écran ne correspond à ce filtre") : root.shown[list.currentIndex] ? root.shown[list.currentIndex].name + " · Entrée pour appliquer" : ""
            }
        }

        DropArea {
            id: drop

            anchors.fill: parent
            keys: ["text/uri-list"]
            onDropped: event => {
                for (const url of event.urls)
                    Wallpapers.add(Paths.fromUrl(url));
            }
        }
    }
}
