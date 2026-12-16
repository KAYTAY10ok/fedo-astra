pragma ComponentBehavior: Bound
import QtQuick
import qs.services

// Blocky digits built from square cells, 3x5 per character (1x5 for the colon).
Row {
    id: root

    property string text: "00:00"
    property real cell: 12
    property color color: Theme.fg
    property real gap: 0
    readonly property var glyphs: ({
        "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001",
        "5": "111100111001111", "6": "111100111101111", "7": "111001001001001", "8": "111101111101111", "9": "111101111001111",
        ":": "01010", "-": "000000111000000", " ": "000000000000000"
    })

    // Width in cells, spacing included, so that callers can fit the text into a box.
    function cells(value: string): real {
        let n = 0;
        for (const c of value)
            n += (c === ":" ? 1 : 3) + 1;
        return n - 1;
    }

    spacing: cell

    Repeater {
        model: root.text.length

        Grid {
            id: glyph

            required property int index
            readonly property string bits: root.glyphs[root.text[index]] || root.glyphs[" "]

            columns: bits.length / 5

            Repeater {
                model: glyph.bits.length

                Item {
                    id: dot

                    required property int index

                    width: root.cell
                    height: root.cell

                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: root.gap / 2
                        antialiasing: false
                        color: root.color
                        visible: glyph.bits[dot.index] === "1"
                    }
                }
            }
        }
    }
}
