import QtQuick

// Shell action in the dock, on the same tile as the applications.
DockTile {
    id: root

    required property string icon
    property string tip: ""
    signal activated

    glyph: icon
    label: tip
    onTapped: root.activated()
}
