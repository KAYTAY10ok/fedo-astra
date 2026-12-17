import QtQuick

// Tells real pointer movement from items that appear or scroll under a still pointer, so that
// opening a surface never changes what the Enter key is about to do.
QtObject {
    id: root

    property point last: Qt.point(-1, -1)

    function moved(area: Item, mouse: var): bool {
        const p = area.mapToItem(null, mouse.x, mouse.y);
        const known = last.x >= 0;
        const far = Math.abs(p.x - last.x) > 1 || Math.abs(p.y - last.y) > 1;
        if (!known || far)
            last = Qt.point(p.x, p.y);
        return known && far;
    }
}
