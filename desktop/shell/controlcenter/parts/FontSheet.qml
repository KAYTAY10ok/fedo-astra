pragma ComponentBehavior: Bound
import QtQuick
import qs.services
import qs.components

// Picks one installed font family.
Sheet {
    id: root

    property bool monospaced: false
    property string current: ""
    property var run: null
    property var families: []
    readonly property var shown: families.filter(f => f.toLowerCase().includes(filter.text.trim().toLowerCase()))

    function pick(heading: string, value: string, mono: bool, callback: var): void {
        title = heading;
        current = value;
        monospaced = mono;
        run = callback;
        filter.text = "";
        Cli.exec(mono ? ["fc-list", ":spacing=100", "family"] : ["fc-list", ":lang=fr", "family"], result => {
            families = [...new Set(result.text.split("\n").map(l => l.split(",")[0].trim()).filter(f => f && !f.startsWith(".")))].sort((a, b) => a.localeCompare(b));
        }, null);
        show();
        filter.input.forceActiveFocus();
    }

    sheetWidth: 520
    sheetHeight: 540

    actions: Btn {
        kind: "ghost"
        text: "Fermer"
        onClicked: root.close()
    }

    Field {
        id: filter

        width: parent.width
        icon: "search"
        placeholder: "Filtrer"
    }

    ListView {
        id: list

        y: 44
        width: parent.width
        height: parent.height - y
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        model: root.shown

        delegate: ListRow {
            id: row

            required property string modelData

            width: list.width
            implicitHeight: 40
            title: ""
            selected: modelData === root.current
            onClicked: {
                const callback = root.run;
                root.close();
                if (callback)
                    callback(modelData);
            }

            Txt {
                anchors.verticalCenter: parent.verticalCenter
                width: row.width - 24
                size: 15
                font.family: row.modelData
                text: row.modelData
            }
        }
    }
}
