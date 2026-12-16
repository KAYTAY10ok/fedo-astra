import QtQuick
import qs.services
import qs.components

// "Are you sure" with one action button.
Sheet {
    id: root

    property string action: "Confirmer"
    property bool dangerous: true
    property var run: null

    function ask(heading: string, text: string, label: string, callback: var): void {
        title = heading;
        detail = text;
        action = label;
        run = callback;
        show();
    }

    actions: [
        Btn {
            kind: "ghost"
            text: "Annuler"
            onClicked: root.close()
        },
        Btn {
            kind: root.dangerous ? "danger" : "primary"
            text: root.action
            onClicked: {
                const callback = root.run;
                root.run = null;
                root.close();
                if (callback)
                    callback();
            }
        }
    ]
}
