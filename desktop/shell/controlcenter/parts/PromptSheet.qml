import QtQuick
import qs.services
import qs.components

// Asks for one line of text.
Sheet {
    id: root

    property string action: "Enregistrer"
    property string placeholder: ""
    property var run: null
    readonly property bool valid: field.text.trim() !== ""

    function ask(heading: string, text: string, value: string, label: string, callback: var): void {
        title = heading;
        detail = text;
        action = label;
        run = callback;
        field.text = value;
        show();
        field.input.forceActiveFocus();
        field.input.selectAll();
    }

    function submit(): void {
        if (!valid)
            return;
        const callback = run;
        const value = field.text.trim();
        run = null;
        close();
        if (callback)
            callback(value);
    }

    actions: [
        Btn {
            kind: "ghost"
            text: "Annuler"
            onClicked: root.close()
        },
        Btn {
            kind: "primary"
            text: root.action
            enabled: root.valid
            onClicked: root.submit()
        }
    ]

    Field {
        id: field

        width: parent.width
        focus: true
        placeholder: root.placeholder
        onAccepted: root.submit()
    }
}
