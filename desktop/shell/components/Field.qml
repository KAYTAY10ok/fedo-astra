import QtQuick
import qs.services

// Single-line text input.
Rectangle {
    id: root

    property alias text: input.text
    property alias input: input
    property string placeholder: ""
    property string icon: ""
    property bool secret: false
    property bool reveal: false
    property bool invalid: false
    signal accepted(string text)
    signal edited(string text)

    implicitWidth: 220
    implicitHeight: 34
    radius: Theme.radius
    color: Theme.card
    border.width: 1
    border.color: invalid ? Theme.danger : input.activeFocus ? Theme.fgDim : Theme.line
    opacity: enabled ? 1 : 0.4

    Icon {
        id: glyph

        visible: root.icon !== ""
        name: root.icon || "search"
        size: 16
        color: Theme.fgDim
        anchors.verticalCenter: parent.verticalCenter
        x: 11
    }

    TextInput {
        id: input

        anchors.fill: parent
        anchors.leftMargin: root.icon !== "" ? 36 : 12
        anchors.rightMargin: root.secret ? 38 : 12
        verticalAlignment: TextInput.AlignVCenter
        clip: true
        color: Theme.fg
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentFg
        selectByMouse: true
        activeFocusOnTab: true
        renderType: Text.NativeRendering
        echoMode: root.secret && !root.reveal ? TextInput.Password : TextInput.Normal
        passwordCharacter: "•"
        font.family: Theme.fontUi
        font.pixelSize: 13
        Accessible.name: root.placeholder
        onAccepted: root.accepted(text)
        onTextEdited: root.edited(text)

        Txt {
            anchors.fill: parent
            visible: input.text === "" && input.preeditText === ""
            kind: "dim"
            color: Theme.muted
            text: root.placeholder
        }
    }

    IconButton {
        visible: root.secret
        anchors.right: parent.right
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        size: 26
        icon: root.reveal ? "eye-off" : "eye"
        tip: root.reveal ? "Masquer" : "Afficher"
        onClicked: root.reveal = !root.reveal
    }
}
