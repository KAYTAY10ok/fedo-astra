import QtQuick
import QtQuick.Effects
import "components"

// Noctis login theme for the Qt 6 greeter of SDDM 0.21.
// SDDM provides: sddm, config, userModel, sessionModel, keyboard, primaryScreen.
Item {
    id: root

    width: 1920
    height: 1080

    readonly property bool animated: config.boolValue("animations")
    readonly property color foreground: config.stringValue("accent") || "#f2f2f2"
    readonly property string uiFont: config.stringValue("font") || "Inter"
    readonly property string clockFont: config.stringValue("clockFont") || uiFont
    readonly property string brandName: config.stringValue("brandName")
    readonly property string brandLogo: config.stringValue("brandLogo")
    readonly property real unit: Math.min(Math.max(Math.min(height / 1080, width / 1500), 0.66), 4)

    // One keyboard, one form: the other screens show the clock until the pointer enters them.
    property bool formVisible: primaryScreen !== false
    // "ready", "checking" or "accepted"
    property string phase: "ready"
    property string notice: ""
    property bool noticeIsError: false
    readonly property bool manualUser: userModel.count === 0 || otherUser
    property bool otherUser: false
    property bool ready: false
    readonly property string userName: manualUser ? loginField.text.trim() : (users.currentItem ? users.currentItem.userName : "")
    readonly property string displayName: manualUser ? loginField.text.trim() : (users.currentItem ? users.currentItem.displayName : "")

    function fileUrl(path) {
        return path === "" ? "" : path.startsWith("/") ? "file://" + path : Qt.resolvedUrl(path)
    }

    function focusForm() {
        if (manualUser && loginField.text === "")
            loginField.grabFocus()
        else
            passwordField.grabFocus()
    }

    function selectUser(index) {
        if (phase !== "ready" || index < 0 || index >= users.count)
            return
        users.currentIndex = index
        passwordField.text = ""
        notice = ""
        passwordField.grabFocus()
    }

    function submit() {
        if (phase !== "ready")
            return
        if (userName === "") {
            focusForm()
            return
        }
        notice = ""
        noticeIsError = false
        phase = "checking"
        passwordField.revealed = false
        sddm.login(userName, passwordField.text, sessionMenu.currentIndex)
    }

    Component.onCompleted: {
        users.currentIndex = Math.min(Math.max(userModel.lastIndex, 0), Math.max(users.count - 1, 0))
        sessionMenu.currentIndex = Math.max(sessionModel.lastIndex, 0)
        ready = true
        focusForm()
        readSystemLayout()
        if (animated)
            entrance.start()
        else
            veil.opacity = 0
    }

    Connections {
        target: sddm

        function onLoginSucceeded() {
            root.phase = "accepted"
            // The session starts while this plays, and may end it at any moment.
            if (root.animated)
                welcome.start()
        }

        function onLoginFailed() {
            root.phase = "ready"
            passwordField.text = ""
            root.noticeIsError = true
            if (root.notice === "")
                root.notice = "Identifiant ou mot de passe incorrect"
            passwordField.grabFocus()
            if (root.animated)
                shake.restart()
        }

        function onInformationMessage(message) {
            // PAM: locked account, expired password...
            root.notice = message.trim()
        }
    }

    // --- background ------------------------------------------------------------------------------

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#1a1a1d" }
            GradientStop { position: 1; color: "#060607" }
        }
    }

    // Blurred at low resolution, then enlarged: same picture, a fraction of the work in 4K.
    Item {
        id: backdrop
        width: 640
        height: Math.max(1, Math.round(640 * root.height / Math.max(1, root.width)))
        visible: wallpaper.status === Image.Ready
        transform: Scale {
            xScale: root.width / backdrop.width
            yScale: root.height / backdrop.height
        }

        Image {
            id: wallpaper
            anchors.fill: parent
            source: root.fileUrl(config.stringValue("background"))
            sourceSize.height: config.realValue("blur") > 0 ? 720 : root.height
            fillMode: Image.PreserveAspectCrop
            smooth: true
            mipmap: true
        }

        MultiEffect {
            anchors.fill: parent
            visible: config.realValue("blur") > 0
            source: wallpaper
            autoPaddingEnabled: false
            blurEnabled: true
            blurMax: 32
            blur: Math.min(config.realValue("blur"), 1)
        }
    }

    Rectangle {
        anchors.fill: parent
        color: "#000000"
        opacity: Math.min(Math.max(config.realValue("dim"), 0), 1)
    }

    // Hides the steps that 8-bit colours leave in a dark blurred picture.
    Image {
        anchors.fill: parent
        visible: backdrop.visible
        source: "noise.png"
        fillMode: Image.Tile
        smooth: false
    }

    // Keeps the bottom row readable over a bright wallpaper.
    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: parent.height * 0.3
        gradient: Gradient {
            GradientStop { position: 0; color: "#00000000" }
            GradientStop { position: 1; color: "#8c000000" }
        }
    }

    HoverHandler {
        onHoveredChanged: if (hovered && !root.formVisible) {
            root.formVisible = true
            root.focusForm()
        }
    }

    // --- clock ------------------------------------------------------------------------------------

    Column {
        id: clock

        property date now: new Date()

        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(root.height * 0.13)
        spacing: Math.round(4 * root.unit)

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatTime(clock.now, config.stringValue("clockFormat") || "HH:mm")
            color: root.foreground
            font.family: root.clockFont
            font.weight: Font.Light
            font.pixelSize: Math.round(148 * root.unit)
            font.features: ({ "tnum": 1 })
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: clock.now.toLocaleDateString(Qt.locale("fr_FR"), "dddd d MMMM")
            color: "#d9ffffff"
            font.family: root.uiFont
            font.pixelSize: Math.round(22 * root.unit)
        }

        Timer {
            interval: 1000
            running: true
            repeat: true
            onTriggered: clock.now = new Date()
        }
    }

    // --- form -------------------------------------------------------------------------------------

    Item {
        id: form

        property real shift: 0

        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: shift
        y: Math.round(root.height * 0.49)
        width: Math.min(root.width * 0.9, 760 * root.unit)
        height: column.height
        visible: root.formVisible
        enabled: root.phase === "ready"

        Column {
            id: column
            width: parent.width
            spacing: Math.round(18 * root.unit)

            // The selected account stays in the middle, the others are smaller on its sides.
            Item {
                id: users

                property int currentIndex: -1
                readonly property int count: people.count
                property Item currentItem: null

                anchors.horizontalCenter: parent.horizontalCenter
                visible: !root.manualUser
                width: parent.width
                height: Math.round(176 * root.unit)

                function refresh() {
                    currentItem = currentIndex >= 0 && currentIndex < people.count ? people.itemAt(currentIndex) : null
                }

                onCurrentIndexChanged: refresh()

                Row {
                    id: strip

                    readonly property real step: Math.round(150 * root.unit)
                    property real position: users.currentIndex

                    x: Math.round(users.width / 2 - (position + 0.5) * step)

                    Behavior on position {
                        enabled: root.animated && root.ready
                        NumberAnimation { duration: 240; easing.type: Easing.OutCubic }
                    }

                    Repeater {
                        id: people
                        model: userModel
                        onItemAdded: users.refresh()
                        onItemRemoved: users.refresh()

                        Item {
                            id: person

                            required property int index
                            required property string name
                            required property string realName
                            required property string icon
                            required property bool needsPassword
                            readonly property string userName: name
                            readonly property string displayName: realName !== "" ? realName : name
                            readonly property bool current: index === users.currentIndex

                            width: strip.step
                            height: users.height
                            opacity: current ? 1 : root.phase === "accepted" ? 0 : personHover.hovered ? 0.85 : 0.5

                            Accessible.role: Accessible.RadioButton
                            Accessible.name: displayName
                            Accessible.checked: current

                            Behavior on opacity {
                                enabled: root.animated
                                NumberAnimation { duration: 160 }
                            }

                            Avatar {
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: Math.round(128 * root.unit)
                                height: width
                                scale: person.current ? 1 : 0.62
                                source: person.icon
                                name: person.displayName
                                fontFamily: root.clockFont

                                Behavior on scale {
                                    enabled: root.animated
                                    NumberAnimation { duration: 240; easing.type: Easing.OutCubic }
                                }
                            }

                            Text {
                                anchors.bottom: parent.bottom
                                anchors.horizontalCenter: parent.horizontalCenter
                                // The greeting takes its place.
                                visible: root.phase !== "accepted" || !root.animated
                                // Alone, a long name may be wider than its column.
                                width: users.count === 1 ? form.width : parent.width
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: person.displayName
                                textFormat: Text.PlainText
                                color: root.foreground
                                font.family: root.uiFont
                                font.weight: Font.Medium
                                font.pixelSize: Math.round((person.current ? 22 : 14) * root.unit)
                            }

                            HoverHandler {
                                id: personHover
                                enabled: !person.current
                                cursorShape: Qt.PointingHandCursor
                            }

                            TapHandler {
                                enabled: !person.current
                                onTapped: root.selectUser(person.index)
                            }
                        }
                    }
                }
            }

            Field {
                id: loginField
                anchors.horizontalCenter: parent.horizontalCenter
                visible: root.manualUser
                width: Math.round(340 * root.unit)
                unit: root.unit
                fontFamily: root.uiFont
                foreground: root.foreground
                placeholder: "Identifiant"
                showSubmit: false
                animated: root.animated
                onAccepted: passwordField.grabFocus()
            }

            Field {
                id: passwordField
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.round(340 * root.unit)
                unit: root.unit
                fontFamily: root.uiFont
                foreground: root.foreground
                placeholder: !root.manualUser && users.currentItem && !users.currentItem.needsPassword ? "Aucun mot de passe requis" : "Mot de passe"
                secret: true
                busy: root.phase === "checking"
                animated: root.animated
                onAccepted: root.submit()
                onLeftPressed: if (!root.manualUser) root.selectUser(users.currentIndex - 1)
                onRightPressed: if (!root.manualUser) root.selectUser(users.currentIndex + 1)
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                width: form.width
                height: Math.round(22 * root.unit)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
                text: passwordField.capsLock || loginField.capsLock ? "Verrouillage des majuscules activé"
                    : root.notice !== "" ? root.notice
                    : ""
                color: root.noticeIsError || passwordField.capsLock ? "#ffffff" : "#ccffffff"
                font.family: root.uiFont
                font.pixelSize: Math.round(14 * root.unit)

                Accessible.role: Accessible.AlertMessage
                Accessible.name: text
            }

            Pill {
                anchors.horizontalCenter: parent.horizontalCenter
                // SDDM hides accounts beyond its display limit, and network accounts.
                visible: userModel.count > 0 && !userModel.containsAllUsers
                unit: root.unit * 0.9
                icon: "user"
                text: root.otherUser ? "Choisir un compte" : "Autre compte"
                fontFamily: root.uiFont
                foreground: root.foreground
                animated: root.animated
                onClicked: {
                    root.otherUser = !root.otherUser
                    passwordField.text = ""
                    root.notice = ""
                    root.focusForm()
                }
            }
        }
    }

    // --- bottom row ---------------------------------------------------------------------------------

    Item {
        id: footer
        anchors.fill: parent
        anchors.margins: Math.round(30 * root.unit)
        visible: root.formVisible
        enabled: root.phase !== "accepted"

        SessionMenu {
            id: sessionMenu
            anchors.left: parent.left
            anchors.bottom: parent.bottom
            z: 10
            model: sessionModel
            unit: root.unit
            fontFamily: root.uiFont
            foreground: root.foreground
            animated: root.animated
            onClosed: root.focusForm()
        }

        // X11 greeter: the layouts of the server, a click selects the next one.
        // Wayland greeter: the layouts of systemd-localed, which the compositor applies.
        Pill {
            id: layoutPill

            readonly property bool switchable: keyboard.enabled && keyboard.layouts.length > 1
            readonly property var active: keyboard.enabled && keyboard.layouts.length > 0 ? keyboard.layouts[keyboard.currentLayout] : null

            anchors.left: sessionMenu.right
            anchors.leftMargin: Math.round(12 * root.unit)
            anchors.bottom: parent.bottom
            visible: text !== ""
            enabled: switchable
            unit: root.unit
            icon: "keyboard"
            text: active ? active.shortName.toUpperCase() : root.systemLayout
            description: "Disposition du clavier : " + text
            fontFamily: root.uiFont
            foreground: root.foreground
            animated: root.animated
            onClicked: {
                keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length
                root.focusForm()
            }
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            height: Math.round(40 * root.unit)
            spacing: Math.round(11 * root.unit)
            opacity: 0.75
            visible: root.width > 1000

            Image {
                anchors.verticalCenter: parent.verticalCenter
                visible: status === Image.Ready
                source: root.fileUrl(root.brandLogo)
                sourceSize.height: Math.round(52 * root.unit)
                height: Math.round(26 * root.unit)
                fillMode: Image.PreserveAspectFit
                mipmap: true
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: root.brandName
                textFormat: Text.PlainText
                color: root.foreground
                font.family: root.uiFont
                font.pixelSize: Math.round(15 * root.unit)
            }
        }

        Row {
            id: powerRow

            property string hint: suspendButton.hinted ? suspendButton.description
                : restartButton.hinted ? restartButton.description
                : powerButton.hinted ? powerButton.description
                : ""

            anchors.right: parent.right
            anchors.bottom: parent.bottom
            spacing: Math.round(10 * root.unit)

            Text {
                height: suspendButton.height
                verticalAlignment: Text.AlignVCenter
                rightPadding: Math.round(6 * root.unit)
                text: powerRow.hint
                color: root.foreground
                font.family: root.uiFont
                font.pixelSize: Math.round(14 * root.unit)
            }

            Pill {
                id: suspendButton
                readonly property bool hinted: hovered || activeFocus
                visible: sddm.canSuspend
                unit: root.unit
                icon: "suspend"
                description: "Mettre en veille"
                foreground: root.foreground
                animated: root.animated
                onClicked: sddm.suspend()
            }

            Pill {
                id: restartButton
                readonly property bool hinted: hovered || activeFocus
                visible: sddm.canReboot
                unit: root.unit
                icon: "restart"
                description: "Redémarrer"
                foreground: root.foreground
                animated: root.animated
                onClicked: sddm.reboot()
            }

            Pill {
                id: powerButton
                readonly property bool hinted: hovered || activeFocus
                visible: sddm.canPowerOff
                unit: root.unit
                icon: "power"
                description: "Éteindre"
                foreground: root.foreground
                animated: root.animated
                onClicked: sddm.powerOff()
            }
        }
    }

    // --- keyboard layout of the system --------------------------------------------------------------

    property string systemLayout: ""

    // SDDM 0.21 knows no layout under Wayland. kwin_wayland --locale1 takes it from
    // systemd-localed, which stores it in this file. Reading it needs QML_XHR_ALLOW_FILE_READ=1
    // (10-noctis.conf); without it the indicator stays hidden.
    function readSystemLayout() {
        if (Qt.platform.pluginName !== "wayland" || (keyboard.enabled && keyboard.layouts.length > 0))
            return
        const request = new XMLHttpRequest()
        request.onreadystatechange = () => {
            if (request.readyState !== XMLHttpRequest.DONE)
                return
            const value = key => {
                const found = request.responseText.match(new RegExp("^" + key + "=[\"']?([A-Za-z0-9_,-]*)", "m"))
                return found ? found[1].split(",") : []
            }
            const variants = value("XKBVARIANT")
            root.systemLayout = value("XKBLAYOUT").filter(name => name !== "").map((name, index) =>
                name.toUpperCase() + (variants[index] ? " (" + variants[index] + ")" : "")).join(" / ")
        }
        request.open("GET", "file:///etc/vconsole.conf")
        request.send()
    }

    // --- animations -----------------------------------------------------------------------------------

    Text {
        id: greeting
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(root.height * 0.49 + 156 * root.unit)
        opacity: 0
        text: root.displayName !== "" ? "Bienvenue, " + root.displayName : "Bienvenue"
        textFormat: Text.PlainText
        color: root.foreground
        font.family: root.clockFont
        font.weight: Font.Light
        font.pixelSize: Math.round(34 * root.unit)
    }

    Rectangle {
        id: veil
        anchors.fill: parent
        color: "#000000"
    }

    NumberAnimation {
        id: entrance
        target: veil
        property: "opacity"
        to: 0
        duration: 450
        easing.type: Easing.OutCubic
    }

    SequentialAnimation {
        id: shake
        loops: 3
        onStopped: form.shift = 0
        NumberAnimation { target: form; property: "shift"; to: 10 * root.unit; duration: 45; easing.type: Easing.OutQuad }
        NumberAnimation { target: form; property: "shift"; to: -10 * root.unit; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: form; property: "shift"; to: 0; duration: 45; easing.type: Easing.InQuad }
    }

    ParallelAnimation {
        id: welcome
        NumberAnimation { targets: [passwordField, loginField, footer, clock]; property: "opacity"; to: 0; duration: 220; easing.type: Easing.OutQuad }
        NumberAnimation { target: users; property: "scale"; to: 1.06; duration: 600; easing.type: Easing.OutCubic }
        SequentialAnimation {
            PauseAnimation { duration: 120 }
            NumberAnimation { target: greeting; property: "opacity"; to: 1; duration: 300; easing.type: Easing.OutQuad }
            PauseAnimation { duration: 500 }
            NumberAnimation { target: veil; property: "opacity"; to: 1; duration: 350; easing.type: Easing.InQuad }
        }
    }
}
