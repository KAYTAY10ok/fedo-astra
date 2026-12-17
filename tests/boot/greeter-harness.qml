import QtQuick
import QtQuick.Window

// Plays the SDDM side of the login theme: refused password, caps lock, several users, session
// list, accepted password. sddm-greeter-qt6 --test-mode cannot do any of it.
//   qml greeter-harness.qml -- <theme directory>
// Prints "SHOT <name>" whenever the screen is worth a look, "ASSERT ..." when a check fails.
Window {
    id: window
    visible: true
    visibility: Window.FullScreen
    color: "black"

    readonly property string themePath: Qt.application.arguments[Qt.application.arguments.length - 1]
    property var requests: []

    // --- what SDDM injects in the context of a theme ---
    readonly property bool primaryScreen: true
    readonly property QtObject config: QtObject {
        readonly property var values: ({
            background: "/tmp/sddmt/wall.png", blur: "0.8", dim: "0.2", animations: "true", brandName: "Noctis",
            brandLogo: "logo.png", accent: "#f2f2f2", font: "Inter", clockFont: "Inter Display", clockFormat: "HH:mm"
        })
        function stringValue(key) { return values[key] || "" }
        function realValue(key) { return Number(values[key] || 0) }
        function intValue(key) { return Math.round(Number(values[key] || 0)) }
        function boolValue(key) { return values[key] === "true" }
    }
    readonly property QtObject keyboard: QtObject {
        property bool enabled: true
        property int currentLayout: 0
        property var layouts: [{ shortName: "fr", longName: "French" }, { shortName: "us", longName: "English (US)" }]
    }
    readonly property QtObject sddm: QtObject {
        property bool canPowerOff: true
        property bool canReboot: true
        property bool canSuspend: true
        property string hostName: "noctis"
        signal loginSucceeded
        signal loginFailed
        signal informationMessage(string message)
        function login(user, password, session) { window.requests.push([user, password, session]) }
        function powerOff() {}
        function reboot() {}
        function suspend() {}
    }
    readonly property ListModel userModel: ListModel {
        property int lastIndex: 1
        property bool containsAllUsers: true
        ListElement { name: "camille"; realName: "Camille"; icon: "file:///usr/share/sddm/faces/.face.icon"; needsPassword: true }
        ListElement { name: "alex"; realName: "Alex Martin"; icon: "file:///tmp/sddmt/face.png"; needsPassword: true }
        ListElement { name: "invite"; realName: "Invité"; icon: "file:///usr/share/sddm/faces/.face.icon"; needsPassword: true }
    }
    readonly property ListModel sessionModel: ListModel {
        property int lastIndex: 0
        ListElement { name: "Hyprland" }
        ListElement { name: "Plasma (Wayland)" }
    }

    Loader {
        id: theme
        anchors.fill: parent
        focus: true
        source: "file://" + window.themePath + "/Main.qml"
    }

    function find(item, property) {
        if (item[property] !== undefined)
            return item
        for (const child of item.children) {
            const found = find(child, property)
            if (found)
                return found
        }
        return null
    }

    function check(condition, text) {
        if (!condition)
            console.warn("ASSERT failed: " + text)
    }

    property int step: 0
    readonly property var steps: [
        () => { check(theme.item.userName === "alex", "last user is selected, got " + theme.item.userName) },
        () => { shot("users") },
        () => {
            window.activeFocusItem.text = "mauvais mot"
            theme.item.submit()
            check(theme.item.phase === "checking", "phase is checking after submit")
            check(window.requests.length === 1 && window.requests[0].join() === "alex,mauvais mot,0", "login arguments " + window.requests)
            theme.item.submit()
            check(window.requests.length === 1, "no second request while the first one runs")
            shot("checking")
        },
        () => {
            window.sddm.loginFailed()
            check(window.activeFocusItem.text === "", "password cleared after a refusal")
            check(theme.item.notice !== "", "error is written")
        },
        () => { shot("error") },
        () => {
            window.activeFocusItem.text = "secret123"
            find(theme.item, "capsLock").parent.children[2].capsLock = true
            shot("caps")
        },
        () => {
            find(theme.item, "capsLock").parent.children[2].capsLock = false
            theme.item.selectUser(2)
            check(theme.item.userName === "invite", "user changes")
            check(window.activeFocusItem.text === "", "password cleared when the user changes")
            find(theme.item, "currentName").toggle()
        },
        () => { shot("sessions") },
        () => {
            const menu = find(theme.item, "currentName")
            check(menu.currentName === "Hyprland", "session name " + menu.currentName)
            menu.currentIndex = 1
            menu.close()
            check(menu.currentName === "Plasma", "session name " + menu.currentName)
            theme.item.selectUser(1)
            window.activeFocusItem.text = "secret123"
            theme.item.submit()
            check(window.requests[1].join() === "alex,secret123,1", "login arguments " + window.requests[1])
            window.sddm.loginSucceeded()
            shotTimer.interval = 450
            shot("welcome")
        },
        () => { console.warn("DONE"); Qt.quit() }
    ]

    function shot(name) {
        shotTimer.name = name
        shotTimer.restart()
    }

    Timer {
        id: shotTimer
        property string name
        interval: 600
        onTriggered: console.warn("SHOT " + name)
    }

    Timer {
        interval: 2600
        running: theme.status === Loader.Ready
        repeat: true
        onTriggered: window.steps[window.step++]()
    }
}
