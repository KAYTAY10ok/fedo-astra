import QtQuick

// Small rounded button: an icon, a text, or both.
Rectangle {
    id: pill

    property real unit: 1
    property string icon
    property string text
    property string description: text
    property string fontFamily
    property color foreground: "#f2f2f2"
    property bool expanded: false
    property bool showChevron: false
    property bool animated: true

    signal clicked

    readonly property bool hovered: hover.hovered && enabled
    readonly property bool iconOnly: text === ""

    implicitHeight: Math.round(40 * unit)
    implicitWidth: iconOnly ? implicitHeight : Math.round(content.implicitWidth + 30 * unit)
    radius: height / 2
    color: press.pressed ? "#40ffffff" : hovered || expanded ? "#2effffff" : "#17ffffff"
    border.width: activeFocus ? Math.max(2, Math.round(2 * unit)) : 1
    border.color: activeFocus ? foreground : "#33ffffff"
    activeFocusOnTab: enabled

    Accessible.role: Accessible.Button
    Accessible.name: description
    Accessible.onPressAction: pill.clicked()

    Keys.onSpacePressed: pill.clicked()
    Keys.onReturnPressed: pill.clicked()
    Keys.onEnterPressed: pill.clicked()

    Behavior on color {
        enabled: pill.animated
        ColorAnimation { duration: 120 }
    }

    Row {
        id: content
        anchors.centerIn: parent
        spacing: Math.round(9 * pill.unit)

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            visible: name !== ""
            name: pill.icon
            size: Math.round(18 * pill.unit)
            color: pill.foreground
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: !pill.iconOnly
            text: pill.text
            color: pill.foreground
            font.family: pill.fontFamily
            font.pixelSize: Math.round(14 * pill.unit)
        }

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            visible: pill.showChevron
            name: "chevron"
            size: Math.round(14 * pill.unit)
            color: pill.foreground
            rotation: pill.expanded ? 180 : 0
        }
    }

    HoverHandler {
        id: hover
        cursorShape: Qt.PointingHandCursor
    }

    TapHandler {
        id: press
        onTapped: pill.clicked()
    }
}
