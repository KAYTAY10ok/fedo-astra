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
    readonly property var plan: Board.layoutOn(screen)
    readonly property var selection: Board.selected >= 0 ? Board.entries[Board.selected] || null : null
    readonly property rect selectionBox: selection ? Board.rectOn(selection, screen) : Qt.rect(0, 0, 0, 0)
    // Widgets switched on for this screen that find no free room on it.
    readonly property int stranded: Board.entries.filter((e, i) => Board.shownOn(e, screen.name) && !plan.cells[i]).length

    focus: true
    Component.onCompleted: forceActiveFocus()
    onSelectionChanged: {
        if (selection === null && drawer === "options")
            drawer = "";
    }
    Keys.onPressed: event => {
        const step = event.modifiers & Qt.ShiftModifier ? 4 : 1;
        const by = ({ [Qt.Key_Left]: [-step, 0], [Qt.Key_Right]: [step, 0], [Qt.Key_Up]: [0, -step], [Qt.Key_Down]: [0, step] })[event.key];
        if (event.key === Qt.Key_Escape) {
            if (drawer !== "")
                drawer = "";
            else
                Board.end();
        } else if (event.key === Qt.Key_Delete && selection) {
            Board.remove(Board.selected);
        } else if (by && selection) {
            const cells = plan.cells[Board.selected];
            const spot = cells ? Catalog.slide(plan.grid, cells, by[0], by[1], Board.taken(Board.selected, screen)) : null;
            if (spot) {
                Board.drag(Board.selected, screen, spot);
                Board.drop(screen);
            }
        } else {
            return;
        }
        event.accepted = true;
    }

    MouseArea {
        anchors.fill: parent
        onPressed: {
            root.forceActiveFocus();
            Board.selected = -1;
            root.drawer = "";
        }
    }

    // The cells widgets snap to.
    Item {
        id: lines

        readonly property int cols: root.plan.grid.cols
        readonly property int rows: root.plan.grid.rows
        readonly property real originX: root.plan.grid.x
        readonly property real originY: root.plan.grid.y

        anchors.fill: parent

        Repeater {
            model: lines.cols + 1

            Rectangle {
                required property int index

                x: lines.originX + index * Catalog.CELL
                y: lines.originY
                width: 1
                height: lines.rows * Catalog.CELL
                color: Theme.alpha(Theme.fg, 0.06)
            }
        }

        Repeater {
            model: lines.rows + 1

            Rectangle {
                required property int index

                x: lines.originX
                y: lines.originY + index * Catalog.CELL
                width: lines.cols * Catalog.CELL
                height: 1
                color: Theme.alpha(Theme.fg, 0.06)
            }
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
            readonly property rect box: Board.rectOn(entry, root.screen)

            visible: kind !== null && box.width > 0 && entry.enabled !== false && Board.onScreen(entry, root.screen.name)
            x: box.x
            y: box.y
            width: box.width
            height: box.height
            z: current ? 1 : 0

            // `edges` are the sides that follow the pointer; all four means that the widget moves.
            // The widget only ever takes free cells: moved, it goes to the free place nearest to the
            // pointer; resized, each side stops at the first neighbour.
            function follow(start: var, dx: real, dy: real, edges: var): void {
                const g = root.plan.grid;
                const others = Board.taken(index, root.screen);
                const least = Catalog.least(g, kind);
                const dc = Math.round(dx / Catalog.CELL);
                const dr = Math.round(dy / Catalog.CELL);
                if (edges.left && edges.right) {
                    const target = Catalog.clamp(g, { col: start.col + dc, row: start.row + dr, cols: start.cols, rows: start.rows }, least);
                    const spot = Catalog.fits(g, target, others) ? target : Catalog.nearest(g, target, others);
                    if (spot)
                        Board.drag(index, root.screen, spot);
                    return;
                }
                let left = start.col;
                let right = start.col + start.cols;
                let top = start.row;
                let bottom = start.row + start.rows;
                if (edges.left)
                    left = Math.max(0, Math.min(left + dc, right - least.cols));
                if (edges.right)
                    right = Math.min(g.cols, Math.max(right + dc, left + least.cols));
                if (edges.top)
                    top = Math.max(0, Math.min(top + dr, bottom - least.rows));
                if (edges.bottom)
                    bottom = Math.min(g.rows, Math.max(bottom + dr, top + least.rows));
                Board.drag(index, root.screen, Catalog.stretch(g, start, { col: left, row: top, cols: right - left, rows: bottom - top }, others));
            }

            component Grip: MouseArea {
                property var edges: ({ left: true, right: true, top: true, bottom: true })
                property point origin
                property var start: null

                preventStealing: true
                onPressed: mouse => {
                    root.forceActiveFocus();
                    Board.selected = frame.index;
                    origin = mapToItem(root, mouse.x, mouse.y);
                    start = root.plan.cells[frame.index] || null;
                }
                onPositionChanged: mouse => {
                    if (!pressed || start === null)
                        return;
                    const p = mapToItem(root, mouse.x, mouse.y);
                    if (Board.moving !== null || Math.abs(p.x - origin.x) + Math.abs(p.y - origin.y) > 3)
                        frame.follow(start, p.x - origin.x, p.y - origin.y, edges);
                }
                onReleased: Board.drop(root.screen)
                onCanceled: Board.moving = null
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
                icon: "layout"
                text: "Réorganiser automatiquement"
                kind: "ghost"
                enabled: Board.entries.some(e => Board.shownOn(e, root.screen.name))
                onClicked: Board.arrange(root.screen)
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
        text: Board.entries.length === 0 ? "Aucun widget : commencez par en ajouter un."
            : root.stranded > 0 ? (root.stranded === 1 ? "Un widget ne tient pas" : root.stranded + " widgets ne tiennent pas") + " sur cet écran : réduisez ou retirez-en."
            : "Glissez pour déplacer, tirez un bord pour redimensionner, double-cliquez pour les options. Les widgets s'alignent sur la grille."
    }
}
