pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import qs.services
import qs.components
import "pages.js" as Pages
// The pages are loaded by name; this import is what makes Quickshell register their directory.
import "pages"

// Settings window. `Ui.settingsPage` names the page on screen, so every popover can lead here.
FloatingWindow {
    id: root

    readonly property var page: Pages.page(Ui.settingsPage)
    readonly property var results: search.text.trim() ? Pages.search(search.text) : null

    title: "Réglages"
    implicitWidth: 1080
    implicitHeight: 740
    minimumSize: Qt.size(820, 520)
    color: "transparent"
    visible: Ui.settingsOpen
    onClosed: Ui.settingsOpen = false
    Component.onCompleted: {
        // Chosen once: a window must not change size when the focus moves to another screen.
        const screen = Ui.focusedScreen;
        if (screen) {
            implicitWidth = Math.min(1080, screen.width - 120);
            implicitHeight = Math.min(740, screen.height - 140);
        }
    }

    function go(id: string): void {
        Ui.settingsPage = id;
    }

    function step(direction: int): void {
        const ids = (results ? results.map(r => r.page) : Pages.PAGES).map(p => p.id);
        const at = ids.indexOf(page.id);
        go(ids[(at + direction + ids.length) % ids.length]);
    }

    Rectangle {
        id: frame

        anchors.fill: parent
        color: Theme.alpha(Theme.bg, Math.max(0.84, Theme.panelOpacity))

        Item {
            id: nav

            width: 248
            height: parent.height

            Row {
                id: brand

                x: 20
                y: 22
                spacing: 11

                Logo {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 26
                }

                Column {
                    anchors.verticalCenter: parent.verticalCenter

                    Txt {
                        kind: "heading"
                        text: "Réglages"
                    }

                    Txt {
                        kind: "caption"
                        text: Brand.name
                    }
                }
            }

            Field {
                id: search

                x: 14
                y: 74
                width: parent.width - 28
                icon: "search"
                placeholder: "Rechercher"
                onEdited: {
                    list.contentY = 0;
                    if (root.results && root.results.length > 0)
                        root.go(root.results[0].page.id);
                }
                input.Keys.onDownPressed: root.step(1)
                input.Keys.onUpPressed: root.step(-1)
                input.Keys.onEscapePressed: {
                    if (search.text !== "")
                        search.text = "";
                    else
                        Ui.settingsOpen = false;
                }
                Component.onCompleted: input.forceActiveFocus()
            }

            Scroller {
                id: list

                anchors.top: search.bottom
                anchors.topMargin: 10
                anchors.bottom: parent.bottom
                width: parent.width - 4
                contentHeight: entries.height

                Column {
                    id: entries

                    x: 14
                    width: parent.width - 24
                    bottomPadding: 16

                    Repeater {
                        model: root.results ? root.results.map(r => Object.assign({ setting: r.setting, first: false }, r.page)) : Pages.PAGES.map((p, i) => Object.assign({ setting: "", first: i === 0 || Pages.PAGES[i - 1].group !== p.group }, p))

                        Column {
                            id: entry

                            required property var modelData
                            readonly property bool current: modelData.id === root.page.id

                            // Brings the entry of a page opened from elsewhere into view.
                            function reveal(): void {
                                if (y < list.contentY)
                                    list.contentY = y;
                                else if (y + height > list.contentY + list.height)
                                    list.contentY = Math.min(y + height - list.height + 12, Math.max(0, list.contentHeight - list.height));
                            }

                            width: parent.width
                            spacing: 2
                            onCurrentChanged: {
                                if (current)
                                    Qt.callLater(reveal);
                            }
                            Component.onCompleted: {
                                if (current)
                                    Qt.callLater(reveal);
                            }

                            Txt {
                                visible: entry.modelData.first
                                x: 10
                                height: 34
                                verticalAlignment: Text.AlignBottom
                                bottomPadding: 6
                                kind: "label"
                                text: entry.modelData.group
                            }

                            ListRow {
                                width: parent.width
                                implicitHeight: detail !== "" ? 44 : 34
                                icon: entry.modelData.icon
                                iconColor: selected ? Theme.fg : Theme.fgDim
                                title: entry.modelData.title
                                detail: entry.modelData.setting
                                selected: entry.current
                                onClicked: root.go(entry.modelData.id)
                            }
                        }
                    }

                    Txt {
                        visible: root.results !== null && root.results.length === 0
                        x: 10
                        width: parent.width - 20
                        topPadding: 12
                        wrapMode: Text.Wrap
                        kind: "dim"
                        text: "Aucun réglage ne correspond."
                    }
                }
            }
        }

        Rectangle {
            x: nav.width
            width: 1
            height: parent.height
            color: Theme.line
        }

        Loader {
            id: content

            anchors.left: nav.right
            anchors.leftMargin: 1
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            source: "pages/" + root.page.file + ".qml"
            opacity: status === Loader.Ready ? 1 : 0

            Behavior on opacity {
                NumberAnimation {
                    duration: Theme.fast
                }
            }
        }

        Rectangle {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 16
            visible: opacity > 0
            opacity: Editor.saving ? 1 : 0
            width: saving.width + 24
            height: 30
            radius: 15
            color: Theme.surfaceAlt
            border.width: 1
            border.color: Theme.line

            Behavior on opacity {
                NumberAnimation {
                    duration: Theme.fast
                }
            }

            Row {
                id: saving

                anchors.centerIn: parent
                spacing: 8

                Spinner {
                    anchors.verticalCenter: parent.verticalCenter
                    size: 13
                }

                Txt {
                    kind: "caption"
                    text: "Enregistrement du profil…"
                }
            }
        }
    }
}
