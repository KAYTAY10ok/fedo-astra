import QtQuick

// Button with the name of the selected session, and the list that opens above it.
Item {
    id: menu

    property var model
    property int currentIndex: 0
    property bool open: false
    property real unit: 1
    property string fontFamily
    property color foreground: "#f2f2f2"
    property bool animated: true
    readonly property int count: entries.count
    readonly property string currentName: titles[currentIndex] || ""
    property var titles: []

    signal closed

    function close() {
        if (open) {
            open = false
            closed()
        }
    }

    function toggle() {
        if (open) {
            close()
        } else {
            list.marked = currentIndex
            open = true
            list.forceActiveFocus()
        }
    }

    visible: count > 0
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight

    // Closes the list without reaching the controls underneath.
    MouseArea {
        parent: menu.parent
        anchors.fill: parent
        visible: menu.open
        z: 5
        onClicked: menu.close()
    }

    Pill {
        id: button
        unit: menu.unit
        icon: "session"
        text: menu.currentName
        description: "Session : " + menu.currentName
        fontFamily: menu.fontFamily
        foreground: menu.foreground
        showChevron: menu.count > 1
        expanded: menu.open
        enabled: menu.count > 1
        animated: menu.animated
        onClicked: menu.toggle()
    }

    Rectangle {
        id: list

        property int marked: 0

        anchors.bottom: button.top
        anchors.bottomMargin: Math.round(10 * menu.unit)
        width: Math.max(button.width, Math.round(240 * menu.unit))
        height: rows.height + Math.round(12 * menu.unit)
        radius: Math.round(16 * menu.unit)
        color: "#f01b1b1e"
        border.width: 1
        border.color: "#40ffffff"
        visible: opacity > 0
        opacity: menu.open ? 1 : 0

        Behavior on opacity {
            enabled: menu.animated
            NumberAnimation { duration: 120 }
        }

        function choose(index) {
            menu.currentIndex = index
            menu.close()
        }

        Keys.onUpPressed: marked = Math.max(0, marked - 1)
        Keys.onDownPressed: marked = Math.min(menu.count - 1, marked + 1)
        Keys.onReturnPressed: choose(marked)
        Keys.onEnterPressed: choose(marked)
        Keys.onSpacePressed: choose(marked)
        Keys.onEscapePressed: menu.close()
        Keys.onTabPressed: menu.close()

        Column {
            id: rows
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: Math.round(6 * menu.unit)
            anchors.verticalCenter: parent.verticalCenter

            Repeater {
                id: entries
                model: menu.model
                onItemAdded: (index, item) => {
                    const titles = menu.titles.slice()
                    titles[index] = item.title
                    menu.titles = titles
                }

                Rectangle {
                    id: row

                    required property int index
                    required property string name
                    // Some desktop files already carry this suffix, and every session here is Wayland.
                    readonly property string title: name.replace(/\s*\(Wayland\)$/i, "")

                    width: rows.width
                    height: Math.round(40 * menu.unit)
                    radius: Math.round(11 * menu.unit)
                    color: list.marked === index ? "#26ffffff" : "transparent"

                    Accessible.role: Accessible.MenuItem
                    Accessible.name: title

                    Text {
                        anchors.left: parent.left
                        anchors.right: tick.left
                        anchors.leftMargin: Math.round(14 * menu.unit)
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.title
                        elide: Text.ElideRight
                        color: menu.foreground
                        font.family: menu.fontFamily
                        font.pixelSize: Math.round(14 * menu.unit)
                    }

                    Icon {
                        id: tick
                        anchors.right: parent.right
                        anchors.rightMargin: Math.round(12 * menu.unit)
                        anchors.verticalCenter: parent.verticalCenter
                        visible: menu.currentIndex === row.index
                        name: "check"
                        size: Math.round(16 * menu.unit)
                        color: menu.foreground
                    }

                    HoverHandler {
                        cursorShape: Qt.PointingHandCursor
                        onHoveredChanged: if (hovered) list.marked = row.index
                    }

                    TapHandler {
                        onTapped: list.choose(row.index)
                    }
                }
            }
        }
    }
}
