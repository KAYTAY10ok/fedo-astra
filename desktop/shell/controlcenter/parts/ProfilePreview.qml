pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Widgets
import qs.services
import qs.components

// Miniature of a graphics profile drawn from its real file: wallpaper, window layout, gaps,
// opacity, bar, dock and widgets.
ClippingRectangle {
    id: root

    required property string profileId
    property var doc: null
    property int revision: 0
    readonly property real zoom: width / 480
    readonly property bool light: doc !== null && doc.theme !== undefined && doc.theme.scheme === "light"
    readonly property color ink: light ? "#18181a" : "#ededed"
    readonly property color paper: light ? "#f5f5f6" : "#0b0b0c"

    function key(path: string, fallback: var): var {
        let node = doc;
        for (const part of path.split(".")) {
            if (node === null || typeof node !== "object" || node[part] === undefined)
                return fallback;
            node = node[part];
        }
        return node;
    }

    function merge(base: var, over: var): var {
        const result = Object.assign({}, base);
        for (const name in over) {
            const both = result[name] && over[name] && typeof result[name] === "object" && typeof over[name] === "object";
            result[name] = both && !Array.isArray(over[name]) ? merge(result[name], over[name]) : over[name];
        }
        return result;
    }

    function load(id: string, children: var): void {
        const done = found => {
            const merged = children ? merge(found, children) : found;
            if (found.extends && found.extends !== id)
                load(found.extends, merged);
            else
                doc = merged;
        };
        Files.readJson(Paths.share + "/profiles/graphics/" + id + ".json", builtin => {
            if (builtin)
                done(builtin);
            else
                Files.readJson(Editor.userFile(id), own => {
                    if (own)
                        done(own);
                });
        });
    }

    function wallpaperPath(): string {
        const path = key("wallpaper.path", "");
        return path.startsWith("/usr/share/noctis/") ? Paths.prefix + path : path;
    }

    radius: Theme.radius
    color: paper
    onProfileIdChanged: load(profileId, null)
    onRevisionChanged: load(profileId, null)
    Component.onCompleted: load(profileId, null)

    Image {
        anchors.fill: parent
        source: root.doc ? Thumbnails.urlFor(root.wallpaperPath(), Wallpapers.isVideo(root.wallpaperPath())) : ""
        sourceSize: Qt.size(480, 270)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }

    Item {
        id: stage

        anchors.fill: parent
        visible: root.doc !== null

        readonly property bool barOn: root.key("shell.bar.enabled", true) === true
        readonly property string barStyle: root.key("shell.bar.style", "floating")
        readonly property bool barBelow: root.key("shell.bar.position", "top") === "bottom"
        readonly property real barHeight: barOn ? (barStyle === "floating" ? 14 : 11) * root.zoom + 3 : 0
        readonly property bool dockOn: root.key("shell.dock.enabled", true) === true && root.key("shell.dock.autohide", false) !== true

        LayoutDiagram {
            anchors.fill: parent
            anchors.topMargin: stage.barBelow ? 0 : stage.barHeight
            anchors.bottomMargin: stage.barBelow ? stage.barHeight : 0
            layout: root.key("hyprland.layout", "dwindle")
            floating: root.key("hyprland.float_by_default", false) === true
            gapIn: root.key("hyprland.gaps_in", 6) * root.zoom * 0.9
            gapOut: root.key("hyprland.gaps_out", 14) * root.zoom * 0.7
            rounding: root.key("hyprland.rounding", 8) * root.zoom
            stroke: root.key("hyprland.border_size", 1) > 0 ? 1 : 0
            fill: Theme.alpha(root.paper, root.key("hyprland.inactive_opacity", 0.8) * 0.85)
            lines: Theme.alpha(root.ink, 0.3)
        }

        Rectangle {
            visible: stage.barOn
            x: stage.barStyle === "floating" ? 6 * root.zoom : 0
            y: (stage.barBelow ? root.height - height - x * 0.6 : x * 0.6)
            width: parent.width - x * 2
            height: stage.barHeight - 3 + (stage.barStyle === "floating" ? 0 : 3)
            radius: stage.barStyle === "floating" ? height / 2 : 0
            color: Theme.alpha(root.paper, 0.72)

            Row {
                anchors.centerIn: parent
                spacing: 4 * root.zoom

                Repeater {
                    model: 4

                    Rectangle {
                        required property int index

                        width: (index === 0 ? 12 : 5) * root.zoom
                        height: 5 * root.zoom
                        radius: height / 2
                        color: Theme.alpha(root.ink, index === 0 ? 0.95 : 0.4)
                    }
                }
            }
        }

        Rectangle {
            visible: stage.dockOn
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 5 * root.zoom
            width: icons.width + 12 * root.zoom
            height: 22 * root.zoom
            radius: 7 * root.zoom
            color: Theme.alpha(root.paper, 0.75)

            Row {
                id: icons

                anchors.centerIn: parent
                spacing: 4 * root.zoom

                Repeater {
                    model: 5

                    Rectangle {
                        width: 14 * root.zoom
                        height: width
                        radius: width * 0.26
                        color: Theme.alpha(root.ink, 0.55)
                    }
                }
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: "transparent"
        border.width: 1
        border.color: Theme.line
    }
}
