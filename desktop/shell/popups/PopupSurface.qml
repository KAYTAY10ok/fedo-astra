import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.components

// Popover hanging from the bar. The surface covers the screen to catch outside clicks, but its
// input region leaves the bar free so that another indicator can be opened directly.
PanelWindow {
    id: root

    required property string name
    property real cardWidth: 360
    property real cardHeight: body.childrenRect.height + padding * 2
    property int padding: 16
    property bool centered: false
    property bool up: false
    default property alias content: body.data
    readonly property real maxCardHeight: height - ShellState.barExtent - 24
    readonly property bool below: ShellState.bar.position !== "bottom"

    screen: Ui.screen
    visible: true
    color: "transparent"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "noctis-popup"
    WlrLayershell.keyboardFocus: up ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    mask: Region {
        y: root.below ? ShellState.barExtent : 0
        width: root.up ? root.width : 0
        height: root.up ? root.height - ShellState.barExtent : 0
    }
    Component.onCompleted: up = Qt.binding(() => Ui.active === root.name)

    anchors {
        top: true
        bottom: true
        left: true
        right: true
    }

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        onPressed: Ui.close()
    }

    Rectangle {
        id: card

        readonly property real margin: ShellState.bar.style === "floating" ? 10 : 6

        width: root.cardWidth
        height: Math.min(root.cardHeight, root.maxCardHeight)
        x: root.centered || Ui.anchorX < 0 ? root.centered || Ui.anchorX >= 0 ? (root.width - width) / 2 : root.width - width - margin : Math.max(margin, Math.min(root.width - width - margin, Ui.anchorX - width / 2))
        y: root.below ? ShellState.barExtent + 6 : root.height - height - ShellState.barExtent - 6
        radius: Theme.radiusPanel
        color: Theme.panel
        border.width: 1
        border.color: Theme.line
        opacity: root.up ? 1 : 0
        clip: true
        transformOrigin: root.below ? Item.Top : Item.Bottom
        scale: root.up ? 1 : 0.97

        Behavior on opacity {
            NumberAnimation {
                duration: Theme.fast
            }
        }

        Behavior on scale {
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        Behavior on height {
            enabled: root.up
            NumberAnimation {
                duration: Theme.normal
                easing.type: Easing.OutCubic
            }
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
        }

        // Popups taller than the screen scroll; those that bound their own height (and scroll
        // inside) never reach this.
        Scroller {
            id: scroll

            readonly property bool overflow: root.cardHeight > root.maxCardHeight

            x: root.padding
            y: root.padding
            // The scroll bar runs in the right padding.
            width: parent.width - root.padding * 2 + Math.min(root.padding, 8)
            height: parent.height - root.padding * 2
            interactive: overflow
            contentHeight: overflow ? root.cardHeight - root.padding * 2 : height

            FocusScope {
                id: body

                readonly property Item focused: Window.activeFocusItem

                width: root.cardWidth - root.padding * 2
                height: scroll.contentHeight
                focus: true
                Keys.onEscapePressed: Ui.close()
                // Down and Up move through the content as Tab does, entering it when nothing is chosen yet.
                Keys.onDownPressed: body.enter(true)
                Keys.onUpPressed: body.enter(false)

                function holds(item: Item): bool {
                    for (let p = item.parent; p; p = p.parent) {
                        if (p === body)
                            return true;
                    }
                    return false;
                }

                function enter(forward: bool): void {
                    const next = (focused || body).nextItemInFocusChain(forward);
                    if (next)
                        next.forceActiveFocus();
                }

                // Keeps the item reached with the keyboard in view.
                onFocusedChanged: {
                    if (!scroll.overflow || !focused || focused === body || !body.holds(focused))
                        return;
                    const top = focused.mapToItem(body, 0, 0).y;
                    if (top < scroll.contentY)
                        scroll.contentY = Math.max(0, top - 8);
                    else if (top + focused.height > scroll.contentY + scroll.height)
                        scroll.contentY = Math.min(scroll.contentHeight - scroll.height, top + focused.height - scroll.height + 8);
                }
            }
        }
    }
}
