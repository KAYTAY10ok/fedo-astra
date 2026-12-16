import QtQuick
import qs.services
import qs.components

// Scrollable settings page: title, short explanation, optional header actions, then the content.
Scroller {
    id: root

    property string title: ""
    property string detail: ""
    property real maxWidth: 820
    property alias actions: tail.data
    default property alias content: body.data

    contentHeight: column.y + column.height + 32

    Column {
        id: column

        x: 32
        y: 26
        width: Math.min(root.width - 64, root.maxWidth)
        spacing: 22

        Item {
            width: parent.width
            height: Math.max(heading.height, tail.height)

            Column {
                id: heading

                width: parent.width - (tail.width > 0 ? tail.width + 20 : 0)
                spacing: 5

                Txt {
                    width: parent.width
                    kind: "title"
                    text: root.title
                }

                Txt {
                    width: parent.width
                    visible: text !== ""
                    wrapMode: Text.Wrap
                    kind: "dim"
                    lineHeight: 1.15
                    text: root.detail
                }
            }

            Row {
                id: tail

                anchors.right: parent.right
                spacing: 8
            }
        }

        Column {
            id: body

            width: parent.width
            spacing: 22
        }
    }
}
