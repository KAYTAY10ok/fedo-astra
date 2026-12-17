pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland
import qs.services
// The widgets are loaded by name; this import is what makes Quickshell register their directory.
import "kinds"

// Desktop widgets: one transparent surface per screen, below the windows. The same surface is
// raised above everything while the widgets are being arranged.
Scope {
    id: root

    readonly property bool editing: Ui.editWidgets

    onEditingChanged: {
        if (editing)
            Board.begin();
    }
    Component.onCompleted: {
        if (editing)
            Board.begin();
    }

    // Window geometry tells which widgets are covered, so that those can stop working.
    Connections {
        target: Hyprland
        enabled: Hypr.available

        function onRawEvent(event: var): void {
            if (/^(openwindow|closewindow|movewindow|changefloatingmode|fullscreen|workspace|focusedmon|minimized)/.test(event.name))
                settle.restart();
        }
    }

    Timer {
        id: settle

        interval: 500
        running: Hypr.available
        onTriggered: {
            Hyprland.refreshToplevels();
            Hyprland.refreshWorkspaces();
        }
    }

    Variants {
        model: Quickshell.screens

        WidgetWindow {}
    }
}
