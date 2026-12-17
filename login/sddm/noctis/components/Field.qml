import QtQuick

// Text or password field. "capsLock" is deduced from the keys: the Wayland greeter of SDDM 0.21
// does not report the state of the keyboard.
Rectangle {
    id: field

    property real unit: 1
    property string fontFamily
    property color foreground: "#f2f2f2"
    property string placeholder
    property bool secret: false
    property bool showSubmit: true
    property bool revealed: false
    property bool busy: false
    property bool animated: true
    property bool capsLock: false
    property alias text: input.text
    property alias input: input

    signal accepted
    signal leftPressed
    signal rightPressed

    function grabFocus() {
        input.forceActiveFocus()
    }

    implicitHeight: Math.round(48 * unit)
    radius: height / 2
    color: "#59000000"
    border.width: 1
    border.color: input.activeFocus ? "#b3ffffff" : "#40ffffff"

    TextInput {
        id: input
        anchors.left: parent.left
        anchors.right: buttons.left
        anchors.leftMargin: Math.round(20 * field.unit)
        anchors.rightMargin: Math.round(8 * field.unit)
        anchors.verticalCenter: parent.verticalCenter
        clip: true
        color: field.foreground
        selectionColor: "#66ffffff"
        selectedTextColor: "#ffffff"
        selectByMouse: true
        echoMode: field.secret && !field.revealed ? TextInput.Password : TextInput.Normal
        passwordCharacter: "•"
        passwordMaskDelay: 0
        inputMethodHints: Qt.ImhNoAutoUppercase | Qt.ImhNoPredictiveText | (field.secret ? Qt.ImhSensitiveData | Qt.ImhHiddenText : 0)
        font.family: field.fontFamily
        font.pixelSize: Math.round(16 * field.unit)
        font.letterSpacing: echoMode === TextInput.Password && text !== "" ? Math.round(3 * field.unit) : 0
        activeFocusOnTab: true
        readOnly: field.busy

        Accessible.role: Accessible.EditableText
        Accessible.name: field.placeholder
        Accessible.passwordEdit: field.secret

        onAccepted: field.accepted()

        Keys.onPressed: event => {
            if (event.key === Qt.Key_CapsLock) {
                field.capsLock = !field.capsLock
            } else if (event.text.length === 1 && event.text.toLowerCase() !== event.text.toUpperCase()) {
                const upper = event.text === event.text.toUpperCase()
                field.capsLock = upper !== Boolean(event.modifiers & Qt.ShiftModifier)
            } else if (event.key === Qt.Key_Escape) {
                input.clear()
            } else if (event.key === Qt.Key_Left && input.text === "") {
                field.leftPressed()
            } else if (event.key === Qt.Key_Right && input.text === "") {
                field.rightPressed()
            }
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            visible: input.text === ""
            text: field.placeholder
            color: "#8cffffff"
            font.family: field.fontFamily
            font.pixelSize: Math.round(15 * field.unit)
        }
    }

    Row {
        id: buttons
        anchors.right: parent.right
        anchors.rightMargin: Math.round(5 * field.unit)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Math.round(2 * field.unit)

        Pill {
            anchors.verticalCenter: parent.verticalCenter
            visible: field.secret && input.text !== "" && !field.busy
            unit: field.unit * 0.9
            icon: field.revealed ? "eye-off" : "eye"
            description: field.revealed ? "Masquer le mot de passe" : "Afficher le mot de passe"
            color: hovered ? "#2effffff" : "transparent"
            border.color: activeFocus ? field.foreground : "transparent"
            animated: field.animated
            onClicked: {
                field.revealed = !field.revealed
                field.grabFocus()
            }
        }

        Rectangle {
            id: submit
            visible: field.showSubmit
            anchors.verticalCenter: parent.verticalCenter
            width: Math.round(38 * field.unit)
            height: width
            radius: width / 2
            color: field.busy ? "transparent" : submitHover.hovered || submit.activeFocus ? "#ffffff" : field.foreground
            opacity: field.busy || input.text !== "" || submit.activeFocus ? 1 : 0.35
            border.width: submit.activeFocus ? Math.max(2, Math.round(2 * field.unit)) : 0
            border.color: "#80000000"
            activeFocusOnTab: !field.busy

            Accessible.role: Accessible.Button
            Accessible.name: "Se connecter"
            Accessible.onPressAction: field.accepted()

            Keys.onSpacePressed: field.accepted()
            Keys.onReturnPressed: field.accepted()
            Keys.onEnterPressed: field.accepted()

            Icon {
                id: submitIcon
                anchors.centerIn: parent
                name: field.busy ? "spinner" : "arrow"
                size: Math.round(18 * field.unit)
                weight: 2
                color: field.busy ? field.foreground : "#0b0b0c"

                RotationAnimator on rotation {
                    running: field.busy && field.animated
                    loops: Animation.Infinite
                    from: 0
                    to: 360
                    duration: 900
                    onStopped: submitIcon.rotation = 0
                }
            }

            HoverHandler {
                id: submitHover
                cursorShape: Qt.PointingHandCursor
            }

            TapHandler {
                enabled: !field.busy
                onTapped: field.accepted()
            }
        }
    }
}
