import QtQuick
import qs.services

// Clickable list line: icon, title, detail, and trailing items supplied by the caller.
Rectangle {
    id: root

    property string icon: ""
    property string title: ""
    property string detail: ""
    property bool selected: false
    property bool clickable: true
    property color iconColor: Theme.fg
    default property alias trailing: tail.data
    readonly property bool hovered: area.containsMouse
    signal clicked

    implicitWidth: 260
    implicitHeight: detail !== "" ? 48 : 38
    radius: Theme.radius
    color: selected ? Theme.cardActive : "transparent"
    border.width: root.activeFocus ? 1 : 0
    border.color: Theme.fgDim
    activeFocusOnTab: root.clickable
    Accessible.role: root.clickable ? Accessible.Button : Accessible.ListItem
    Accessible.name: root.title
    Accessible.description: root.detail
    Accessible.onPressAction: root.press()
    Keys.onReturnPressed: root.press()
    Keys.onEnterPressed: root.press()
    Keys.onSpacePressed: root.press()
    // Up and Down walk through the rows of a menu or a list as Tab does.
    Keys.onDownPressed: root.step(true)
    Keys.onUpPressed: root.step(false)

    function press(): void {
        if (root.clickable && root.enabled)
            root.clicked();
    }

    function step(forward: bool): void {
        const next = root.nextItemInFocusChain(forward);
        if (next)
            next.forceActiveFocus();
    }

    MouseArea {
        id: area

        anchors.fill: parent
        enabled: root.clickable
        hoverEnabled: true
        cursorShape: root.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: root.clicked()
    }

    HoverFill {
        area: area
    }

    Icon {
        id: glyph

        visible: root.icon !== ""
        x: 10
        anchors.verticalCenter: parent.verticalCenter
        name: root.icon || "check"
        size: 18
        color: root.iconColor
    }

    Column {
        anchors.left: parent.left
        anchors.leftMargin: root.icon !== "" ? 40 : 12
        anchors.right: tail.left
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        spacing: 2

        Txt {
            width: parent.width
            text: root.title
            font.weight: root.selected ? Font.DemiBold : Font.Normal
        }

        Txt {
            width: parent.width
            visible: text !== ""
            kind: "caption"
            text: root.detail
        }
    }

    Row {
        id: tail

        anchors.right: parent.right
        anchors.rightMargin: 8
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
    }
}
