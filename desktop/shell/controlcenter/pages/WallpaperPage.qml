pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "../parts"

Page {
    id: root

    property string monitor: ""
    property var options: null
    readonly property bool animated: Wallpapers.isVideo(Wallpapers.current)

    title: "Fond d'écran"
    detail: "Images et vidéos, pour tous les écrans ou pour un seul. Les fonds animés s'arrêtent quand une fenêtre les recouvre."
    maxWidth: 1000
    Component.onCompleted: {
        Wallpapers.load();
        readOptions();
    }

    function readOptions(): void {
        Cli.noctis(["wallpaper", "settings"], result => options = result.ok && result.data.slideshow_minutes !== undefined ? result.data : null, { silent: true });
    }

    function setOption(name: string, value: string): void {
        Cli.noctis(["wallpaper", "settings", name, value], readOptions, { title: "Réglage non enregistré" });
    }

    actions: [
        Btn {
            icon: "overview"
            text: "Carrousel"
            onClicked: Ui.toggle("wallpapers", null, -1)
        },
        Btn {
            icon: "plus"
            text: "Ajouter"
            onClicked: picker.pick("Choisir un fond d'écran", ["png", "jpg", "jpeg", "webp", "avif", "jxl", "bmp", "gif", "mp4", "webm", "mkv", "mov"], path => Wallpapers.add(path))
        }
    ]

    Rectangle {
        id: hero

        width: parent.width
        height: 196
        radius: Theme.radiusCard
        color: Theme.card
        border.width: 1
        border.color: Theme.line

        Cover {
            id: picture

            x: 12
            y: 12
            width: Math.round(height * 16 / 9)
            height: parent.height - 24
            fallback: "image"
            source: Wallpapers.current ? Thumbnails.urlFor(Wallpapers.current, root.animated) : ""
        }

        Column {
            anchors.left: picture.right
            anchors.leftMargin: 22
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12

            Column {
                width: parent.width
                spacing: 4

                Txt {
                    kind: "label"
                    text: "Fond actuel"
                }

                Txt {
                    width: parent.width
                    kind: "heading"
                    text: Wallpapers.current ? Paths.baseName(Wallpapers.current).replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ") : "Aucun"
                }

                Txt {
                    width: parent.width
                    kind: "caption"
                    elide: Text.ElideMiddle
                    text: Wallpapers.current ? Paths.pretty(Wallpapers.current) : ""
                }
            }

            Row {
                spacing: 8

                Btn {
                    icon: "next"
                    text: "Suivant"
                    busy: Cli.isBusy("wallpaper-set")
                    onClicked: Wallpapers.next()
                }

                Btn {
                    visible: root.animated
                    icon: Wallpapers.paused ? "play" : "pause"
                    text: Wallpapers.paused ? "Reprendre" : "Figer"
                    busy: Cli.isBusy("wallpaper-pause")
                    onClicked: Wallpapers.setPaused(!Wallpapers.paused)
                }
            }

            Segmented {
                visible: Quickshell.screens.length > 1
                options: [{ id: "", name: "Tous les écrans" }, ...Quickshell.screens.map(s => ({ id: s.name, name: s.name }))]
                value: root.monitor
                onChosen: id => root.monitor = id
            }
        }
    }

    Group {
        title: "Comportement"

        SwitchRow {
            title: "Accorder les couleurs au fond d'écran"
            detail: "À chaque changement de fond, la palette de l'interface est recalculée."
            checked: Prefs.get("wallpaperAutoColors")
            onSwitched: on => {
                Prefs.set("wallpaperAutoColors", on);
                if (on)
                    Cli.noctis(["theme", "from-wallpaper"], null, { title: "Couleurs du fond d'écran" });
            }
        }

        SwitchRow {
            title: "Arrêter l'animation quand elle est cachée"
            detail: "Le fond animé se met en pause derrière une fenêtre en plein écran."
            path: "wallpaper.pause_when_covered"
            fallback: true
        }

        SlideRow {
            title: "Images par seconde des fonds animés"
            detail: "Moins d'images, moins d'énergie consommée."
            path: "wallpaper.fps_limit"
            fallback: 30
            from: 10
            to: 60
            step: 5
            format: v => Math.round(v) + " i/s"
        }

        SwitchRow {
            visible: root.options !== null
            title: "Arrêter l'animation sur batterie"
            checked: root.options !== null && root.options.pause_on_battery === true
            onSwitched: on => root.setOption("--pause-on-battery", on ? "on" : "off")
        }

        ChoiceRow {
            visible: root.options !== null
            title: "Diaporama"
            detail: "Change de fond automatiquement."
            options: [{ id: 0, name: "Jamais" }, { id: 15, name: "15 min" }, { id: 60, name: "1 h" }, { id: 1440, name: "1 jour" }]
            value: root.options ? root.options.slideshow_minutes : 0
            onChosen: id => root.setOption("--slideshow", String(id))
        }
    }

    Banner {
        visible: Wallpapers.error !== ""
        width: parent.width
        kind: "danger"
        text: Wallpapers.error
    }

    Grid {
        id: grid

        readonly property real cell: (width - spacing * (columns - 1)) / columns

        width: parent.width
        columns: Math.max(3, Math.floor(width / 210))
        spacing: 12

        Repeater {
            model: Wallpapers.list

            Item {
                id: thumb

                required property var modelData
                readonly property bool current: modelData.path === Wallpapers.current

                width: grid.cell
                height: Math.round(width * 9 / 16) + 26

                Cover {
                    id: image

                    width: parent.width
                    height: Math.round(width * 9 / 16)
                    fallback: thumb.modelData.video ? "video" : "image"
                    source: Thumbnails.urlFor(thumb.modelData.path, thumb.modelData.video)
                }

                Rectangle {
                    anchors.fill: image
                    radius: image.radius
                    color: area.containsMouse ? Theme.alpha(Theme.fg, 0.08) : "transparent"
                    border.width: thumb.current ? 2 : 1
                    border.color: thumb.current ? Theme.accent : Theme.line
                }

                Icon {
                    x: image.width - width - 8
                    y: 8
                    visible: thumb.modelData.video
                    name: "video"
                    size: 16
                    color: "#ffffff"
                }

                Txt {
                    anchors.top: image.bottom
                    anchors.topMargin: 6
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    kind: "caption"
                    color: thumb.current ? Theme.fg : Theme.fgDim
                    text: Clock.capital(thumb.modelData.name)
                }

                MouseArea {
                    id: area

                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: Wallpapers.apply(thumb.modelData.path, root.monitor)
                }
            }
        }
    }

    FilePicker {
        id: picker
    }
}
