// Plasma session splash: the Noctis mark, then a hairline that follows the start-up stages.
import QtQuick
import org.kde.kirigami as Kirigami

Rectangle {
    id: root
    color: "#000000"

    property int stage // set by ksplashqml, 1 to 6

    onStageChanged: {
        if (stage === 2) {
            fade.to = 1;
            fade.start();
        } else if (stage === 5) {
            fade.to = 0;
            fade.start();
        }
    }

    Item {
        id: content
        anchors.fill: parent
        opacity: 0

        Image {
            id: mark
            readonly property real size: Kirigami.Units.gridUnit * 7
            anchors.centerIn: parent
            source: "images/noctis-mark.svg"
            sourceSize: Qt.size(size, size)
            asynchronous: true
        }

        Rectangle {
            id: track
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: mark.bottom
            anchors.topMargin: Kirigami.Units.gridUnit * 3
            width: Kirigami.Units.gridUnit * 9
            height: 2
            radius: 1
            color: "#1b1b1e"

            Rectangle {
                height: parent.height
                radius: 1
                color: "#d8d8d8"
                width: parent.width * Math.min(1, root.stage / 5)

                Behavior on width {
                    NumberAnimation {
                        duration: Kirigami.Units.veryLongDuration
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    NumberAnimation {
        id: fade
        target: content
        property: "opacity"
        duration: Kirigami.Units.veryLongDuration
        easing.type: Easing.InOutQuad
    }
}
