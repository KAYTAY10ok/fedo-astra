import QtQuick
import Quickshell
import qs.services

// A surface loaded from its own file. If that file is absent or broken, the problem is logged,
// the user is told when they asked for it, and the rest of the shell keeps working.
SurfaceLoader {
    id: root

    // Path relative to the shell directory.
    required property string file
    // Shown in the error notification; leave empty for surfaces nobody asked for explicitly.
    property string title: ""
    property bool tried: false
    signal failed

    function prepare(): void {
        if (!wanted)
            tried = false;
        if (!wanted || tried || component !== null)
            return;
        tried = true;
        const loaded = Qt.createComponent(Qt.resolvedUrl("../" + file));
        if (loaded.status === Component.Ready) {
            component = loaded;
            return;
        }
        console.warn(file + ": " + loaded.errorString());
        if (title !== "")
            Toasts.error(title, "Cette partie de l'interface n'a pas pu être chargée. Détails : journalctl --user -b");
        failed();
    }

    active: (wanted || lingering) && component !== null
    onWantedChanged: Qt.callLater(prepare)
    Component.onCompleted: Qt.callLater(prepare)
}
