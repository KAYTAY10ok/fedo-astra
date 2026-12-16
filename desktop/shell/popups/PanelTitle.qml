import QtQuick
import qs.services
import qs.components

// Popover header: title on the left, controls on the right.
Item {
    id: root

    property string text: ""
    property string page: ""
    default property alias trailing: tail.data

    width: parent ? parent.width : implicitWidth
    implicitHeight: 30

    Txt {
        anchors.verticalCenter: parent.verticalCenter
        kind: "heading"
        text: root.text
    }

    Row {
        id: tail

        anchors.right: gear.visible ? gear.left : parent.right
        anchors.rightMargin: gear.visible ? 6 : 0
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
    }

    IconButton {
        id: gear

        visible: root.page !== ""
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        size: 28
        icon: "gear"
        tip: "Réglages"
        onClicked: Ui.openSettings(root.page)
    }
}
