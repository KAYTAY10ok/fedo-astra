pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components
import "catalog.js" as Catalog

// Editing surface drawn over the widgets of one screen: move, resize, add, configure, remove.
FocusScope {
    id: root

    required property var screen
    // "", "catalog" or "options"
    property string drawer: ""
    property bool snapping: true
    property var guides: []
    readonly property int grid: 8
    readonly property var selection: Board.selected >= 0 ? Board.entries[Board.selected] || null : null
    readonly property rect selectionBox: selection ? Board.rect(Board.at(Board.selected), width, height) : Qt.rect(0, 0, 0, 0)

    focus: true
    Component.onCompleted: forceActiveFocus()
    onSelectionChanged: {
        if (selection === null && drawer === "options")
            drawer = "";
    }
    Keys.onPressed: event => {
        const step = event.modifiers & Qt.ShiftModifier ? 1 : grid;
        const by = ({ [Qt.Key_Left]: [-step, 0], [Qt.Key_Right]: [step, 0], [Qt.Key_Up]: [0, -step], [Qt.Key_Down]: [0, step] })[event.key];
        if (event.key === Qt.Key_Escape) {
            if (drawer !== "")
                drawer = "";
            else
                Board.end();
        } else if (event.key === Qt.Key_Delete && selection) {
            Board.remove(Board.selected);
        } else if (by && selection) {
            const b = selectionBox;
            Board.drag(Board.selected, Qt.rect(Math.max(0, Math.min(width - b.width, b.x + by[0])), Math.max(0, Math.min(height - b.height, b.y + by[1])), b.width, b.height), width, height);
            Board.drop();
        } else {
            return;
        }
        event.accepted = true;
    }

    // Nearest alignment of one axis. `probes` are the coordinates that may stick to a stop.
    function stick(probes: var, stops: var, fallback: real): var {
        let best = null;
        for (const stop of stops) {
            for (const at of probes) {
                const gap = stop - at;
                if (Math.abs(gap) <= 7 && (best === null || Math.abs(gap) < Math.abs(best.gap)))
                    best = { gap: gap, stop: stop };
            }
        }
        return best || { gap: Math.round(fallback / grid) * grid - fallback, stop: -1 };
    }

    // Aligns a box being dragged with the other widgets, the middle of the screen or the grid.
    function align(index: int, box: rect, edges: var): rect {
        guides = [];
        if (!snapping)
            return box;
        const others = Board.entries.filter((e, i) => i !== index && e.enabled !== false && Board.onScreen(e, screen.name)).map(e => Board.rect(e, width, height));
        const pick = (near, far, start, size) => near && far ? [start, start + size, start + size / 2] : near ? [start] : far ? [start + size] : [];
        const h = stick(pick(edges.left, edges.right, box.x, box.width), [width / 2, ...[].concat(...others.map(o => [o.x, o.x + o.width]))], edges.left ? box.x : box.x + box.width);
        const v = stick(pick(edges.top, edges.bottom, box.y, box.height), [height / 2, ...[].concat(...others.map(o => [o.y, o.y + o.height]))], edges.top ? box.y : box.y + box.height);
        guides = [{ vertical: true, at: h.stop }, { vertical: false, at: v.stop }].filter(g => g.at >= 0);
        const left = box.x + (edges.left ? h.gap : 0);
        const right = box.x + box.width + (edges.right ? h.gap : 0);
        const top = box.y + (edges.top ? v.gap : 0);
        const bottom = box.y + box.height + (edges.bottom ? v.gap : 0);
        return Qt.rect(left, top, right - left, bottom - top);
    }

    MouseArea {
        anchors.fill: parent
        onPressed: {
            root.forceActiveFocus();
            Board.selected = -1;
            root.drawer = "";
        }
    }

    Repeater {
        model: root.guides

        Rectangle {
            required property var modelData

            x: modelData.vertical ? modelData.at : 0
            y: modelData.vertical ? 0 : modelData.at
            width: modelData.vertical ? 1 : root.width
            height: modelData.vertical ? root.height : 1
            color: Theme.alpha(Theme.fg, 0.4)
        }
    }

    Repeater {
        model: Board.entries.length

        Item {
            id: frame

            required property int index
            readonly property var entry: Board.at(index)
            readonly property var kind: entry.id ? Catalog.kind(entry.id) : null
            readonly property bool current: Board.selected === index
            readonly property rect box: Board.rect(entry, root.width, root.height)

            visible: kind !== null && entry.enabled !== false && Board.onScreen(entry, root.screen.name)
            x: box.x
            y: box.y
            width: box.width
            height: box.height
            z: current ? 1 : 0

            // `edges` are the sides that follow the pointer; all four means that the widget moves.
            function follow(start: rect, dx: real, dy: real, edges: var): void {
                const left = start.x + (edges.left ? dx : 0);
                const right = start.x + start.width + (edges.right ? dx : 0);
                const top = start.y + (edges.top ? dy : 0);
                const bottom = start.y + start.height + (edges.bottom ? dy : 0);
                const b = root.align(index, Qt.rect(left, top, right - left, bottom - top), edges);
                if (edges.left && edges.right) {
                    Board.drag(index, Qt.rect(Math.max(0, Math.min(root.width - b.width, b.x)), Math.max(0, Math.min(root.height - b.height, b.y)), b.width, b.height), root.width, root.height);
                    return;
                }
                const x1 = edges.left ? Math.max(0, Math.min(b.x, start.x + start.width - kind.least[0])) : start.x;
                const x2 = edges.right ? Math.min(root.width, Math.max(b.x + b.width, start.x + kind.least[0])) : start.x + start.width;
                const y1 = edges.top ? Math.max(0, Math.min(b.y, start.y + start.height - kind.least[1])) : start.y;
                const y2 = edges.bottom ? Math.min(root.height, Math.max(b.y + b.height, start.y + kind.least[1])) : start.y + start.height;
                Board.drag(index, Qt.rect(x1, y1, x2 - x1, y2 - y1), root.width, root.height);
            }

            component Grip: MouseArea {
                property var edges: ({ left: true, right: true, top: true, bottom: true })
                property point origin
                property rect start

                preventStealing: true
                onPressed: mouse => {
                    root.forceActiveFocus();
                    Board.selected = frame.index;
                    origin = mapToItem(root, mouse.x, mouse.y);
                    start = frame.box;
                }
                onPositionChanged: mouse => {
                    if (!pressed)
                        return;
                    const p = mapToItem(root, mouse.x, mouse.y);
                    if (Board.moving !== null || Math.abs(p.x - origin.x) + Math.abs(p.y - origin.y) > 3)
                        frame.follow(start, p.x - origin.x, p.y - origin.y, edges);
                }
                onReleased: {
                    root.guides = [];
                    Board.drop();
                }
                onCanceled: {
                    root.guides = [];
                    Board.moving = null;
                }
            }

            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusCard
                color: frame.current ? Theme.alpha(Theme.fg, 0.05) : body.containsMouse ? Theme.alpha(Theme.fg, 0.03) : "transparent"
                border.width: frame.current ? 2 : 1
                border.color: frame.current ? Theme.accent : body.containsMouse ? Theme.fgDim : Theme.lineStrong
            }

            Grip {
                id: body

                anchors.fill: parent
                hoverEnabled: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                onDoubleClicked: root.drawer = "options"
            }

            Repeater {
                model: frame.current ? [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]] : []

                Rectangle {
                    id: handle

                    required property var modelData
                    readonly property int dx: modelData[0]
                    readonly property int dy: modelData[1]

                    x: (dx + 1) / 2 * frame.width - width / 2
                    y: (dy + 1) / 2 * frame.height - height / 2
                    width: 10
                    height: 10
                    radius: 5
                    color: Theme.bg
                    border.width: 2
                    border.color: Theme.accent

                    Grip {
                        anchors.fill: parent
                        anchors.margins: -7
                        edges: ({ left: handle.dx < 0, right: handle.dx > 0, top: handle.dy < 0, bottom: handle.dy > 0 })
                        cursorShape: handle.dx === 0 ? Qt.SizeVerCursor : handle.dy === 0 ? Qt.SizeHorCursor : handle.dx === handle.dy ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor
                    }
                }
            }
        }
    }

    // Tools of the selected widget, above it or below it when there is no room.
    Rectangle {
        id: tools

        readonly property rect box: root.selectionBox

        visible: root.selection !== null && Board.onScreen(root.selection, root.screen.name) && Board.moving === null
        x: Math.max(8, Math.min(root.width - width - 8, box.x + box.width / 2 - width / 2))
        y: box.y >= height + 18 ? box.y - height - 12 : Math.min(root.height - height - 8, box.y + box.height + 12)
        z: 2
        width: line.width + 16
        height: 38
        radius: 19
        color: Theme.bgAlt
        border.width: 1
        border.color: Theme.lineStrong

        MouseArea {
            anchors.fill: parent
        }

        Row {
            id: line

            x: 8
            anchors.verticalCenter: parent.verticalCenter
            spacing: 4

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                leftPadding: 8
                rightPadding: 8
                font.weight: Font.DemiBold
                size: 12
                text: root.selection ? (Catalog.kind(root.selection.id) || { name: root.selection.id }).name : ""
            }

            IconButton {
                size: 28
                icon: "sliders"
                tip: "Options du widget"
                active: root.drawer === "options"
                onClicked: root.drawer = root.drawer === "options" ? "" : "options"
            }

            IconButton {
                size: 28
                icon: "trash"
                tip: "Retirer (Suppr)"
                onClicked: Board.remove(Board.selected)
            }
        }
    }

    Rectangle {
        id: panel

        // Keeps its content during the closing animation.
        property string shown: "catalog"
        property bool onLeft: true

        // Away from the widget being configured. New widgets appear on the right, hence a catalogue on the left.
        Binding on onLeft {
            when: root.drawer !== ""
            value: root.drawer === "catalog" || root.selectionBox.x + root.selectionBox.width / 2 > root.width / 2
            restoreMode: Binding.RestoreNone
        }

        visible: opacity > 0
        opacity: root.drawer === "" ? 0 : 1
        z: 3
        x: onLeft ? 24 : root.width - width - 24
        y: 24
        width: 320
        height: shown === "options" ? Math.min(options.height + 78, root.height - 130) : root.height - 130
        radius: Theme.radiusPanel
        color: Theme.bgAlt
        border.width: 1
        border.color: Theme.lineStrong

        Connections {
            target: root

            function onDrawerChanged(): void {
                if (root.drawer !== "")
                    panel.shown = root.drawer;
            }
        }

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.fast
            }
        }

        MouseArea {
            anchors.fill: parent
            onWheel: wheel => wheel.accepted = true
        }

        Txt {
            x: 18
            y: 18
            kind: "heading"
            text: panel.shown === "catalog" ? "Ajouter un widget" : root.selection ? (Catalog.kind(root.selection.id) || { name: "Options" }).name : "Options"
        }

        IconButton {
            anchors.right: parent.right
            anchors.rightMargin: 12
            y: 12
            size: 30
            icon: "close"
            tip: "Fermer"
            onClicked: root.drawer = ""
        }

        Scroller {
            anchors.fill: parent
            anchors.topMargin: 54
            anchors.bottomMargin: 8
            visible: panel.shown === "options"
            contentHeight: options.height + 16

            WidgetOptions {
                id: options

                x: 18
                width: parent.width - 36
                index: Board.selected
            }
        }

        Scroller {
            anchors.fill: parent
            anchors.topMargin: 54
            anchors.bottomMargin: 8
            visible: panel.shown === "catalog"
            contentHeight: catalog.height + 16

            Column {
                id: catalog

                x: 10
                width: parent.width - 24

                Repeater {
                    model: Catalog.KINDS.map((k, i) => ({ kind: k, first: i === 0 || Catalog.KINDS[i - 1].group !== k.group }))

                    Column {
                        id: item

                        required property var modelData
                        readonly property bool present: Board.isOn(modelData.kind.id)

                        width: parent ? parent.width : 0

                        Txt {
                            visible: item.modelData.first
                            x: 10
                            height: 32
                            verticalAlignment: Text.AlignBottom
                            bottomPadding: 6
                            kind: "label"
                            text: Catalog.GROUPS[item.modelData.kind.group]
                        }

                        ListRow {
                            width: parent.width
                            implicitHeight: detail !== "" ? 46 : 36
                            icon: item.modelData.kind.icon
                            iconColor: Theme.fgDim
                            title: item.modelData.kind.name
                            detail: item.modelData.kind.internet ? "Utilise Internet" : ""
                            onClicked: Board.add(item.modelData.kind.id, root.screen)

                            Icon {
                                name: item.present ? "check" : "plus"
                                size: 16
                                color: item.present ? Theme.ok : Theme.fgDim
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 28
        z: 2
        width: bar.width + 24
        height: 54
        radius: 27
        color: Theme.bgAlt
        border.width: 1
        border.color: Theme.lineStrong

        MouseArea {
            anchors.fill: parent
        }

        Row {
            id: bar

            anchors.centerIn: parent
            spacing: 8

            Btn {
                icon: "plus"
                text: "Ajouter"
                kind: root.drawer === "catalog" ? "primary" : "normal"
                onClicked: root.drawer = root.drawer === "catalog" ? "" : "catalog"
            }

            Btn {
                icon: "overview"
                text: root.snapping ? "Alignement actif" : "Alignement libre"
                kind: "ghost"
                onClicked: root.snapping = !root.snapping
            }

            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: 1
                height: 22
                color: Theme.line
            }

            Btn {
                kind: "ghost"
                text: "Annuler"
                onClicked: Board.cancel()
            }

            Btn {
                kind: "primary"
                icon: "check"
                text: "Terminé"
                onClicked: Board.end()
            }
        }
    }

    Rectangle {
        anchors.centerIn: advice
        width: advice.width + 24
        height: 24
        radius: 12
        color: Theme.alpha(Theme.bgAlt, 0.8)
    }

    Txt {
        id: advice

        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 94
        kind: "caption"
        text: Board.entries.length === 0 ? "Aucun widget : commencez par en ajouter un." : "Glissez pour déplacer, tirez un bord pour redimensionner, double-cliquez pour les options."
    }
}
