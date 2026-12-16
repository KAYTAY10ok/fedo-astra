pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Month calendar, weeks starting on Monday. The wheel and the arrows change the month.
Column {
    id: root

    property int offset: 0
    property real cell: 32
    property bool navigation: true
    readonly property date first: new Date(Clock.now.getFullYear(), Clock.now.getMonth() + offset, 1)
    readonly property int lead: (first.getDay() + 6) % 7
    readonly property int days: new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()
    readonly property int rows: Math.ceil((lead + days) / 7)

    spacing: 6
    width: cell * 7

    Item {
        width: parent.width
        height: 28

        Txt {
            x: 8
            anchors.verticalCenter: parent.verticalCenter
            kind: "heading"
            text: Clock.capital(root.first.toLocaleDateString(Clock.locale, "MMMM yyyy"))
        }

        Row {
            visible: root.navigation
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            IconButton {
                visible: root.offset !== 0
                size: 26
                icon: "rollback"
                tip: "Aujourd'hui"
                onClicked: root.offset = 0
            }

            IconButton {
                size: 26
                icon: "left"
                tip: "Mois précédent"
                onClicked: root.offset--
            }

            IconButton {
                size: 26
                icon: "right"
                tip: "Mois suivant"
                onClicked: root.offset++
            }
        }
    }

    Row {
        Repeater {
            model: ["L", "M", "M", "J", "V", "S", "D"]

            Txt {
                required property string modelData

                width: root.cell
                height: 20
                horizontalAlignment: Text.AlignHCenter
                kind: "caption"
                color: Theme.muted
                text: modelData
            }
        }
    }

    Grid {
        columns: 7

        Repeater {
            model: root.rows * 7

            Item {
                id: day

                required property int index
                readonly property int number: index - root.lead + 1
                readonly property bool inside: number >= 1 && number <= root.days
                readonly property bool today: root.offset === 0 && number === Clock.now.getDate()

                width: root.cell
                height: root.cell

                Rectangle {
                    anchors.centerIn: parent
                    visible: day.today
                    width: Math.min(28, root.cell - 2)
                    height: width
                    radius: width / 2
                    color: Theme.accent
                }

                Txt {
                    anchors.centerIn: parent
                    visible: day.inside
                    size: 12
                    font.weight: day.today ? Font.Bold : Font.Normal
                    color: day.today ? Theme.accentFg : day.index % 7 > 4 ? Theme.fgDim : Theme.fg
                    text: day.number
                }
            }
        }
    }

    WheelHandler {
        enabled: root.navigation
        onWheel: event => root.offset += event.angleDelta.y > 0 ? -1 : 1
    }
}
