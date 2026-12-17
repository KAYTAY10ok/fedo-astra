import QtQuick
import qs.services
import qs.components

Tile {
    id: root

    typing: !Weather.enabled

    WeatherCard {
        width: parent.width
        visible: root.live
        forecast: root.option("forecast") === true && root.body.height > 150
    }
}
