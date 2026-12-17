import QtQuick
import QtQuick.Effects

// Round picture, or the initial of the name when the account has no picture of its own.
Item {
    id: avatar

    property string source
    property string name
    property string fontFamily
    property color ringColor: "#59ffffff"

    // SDDM answers with its generic face when it finds nothing for the account.
    readonly property bool hasPicture: source !== "" && !/\/sddm\/faces\/\.face\.icon$/.test(source)
    readonly property bool pictureReady: hasPicture && picture.status === Image.Ready

    Rectangle {
        id: disc
        anchors.fill: parent
        radius: width / 2
        visible: !avatar.pictureReady
        gradient: Gradient {
            GradientStop { position: 0; color: "#4a4a4e" }
            GradientStop { position: 1; color: "#232326" }
        }

        Text {
            anchors.centerIn: parent
            text: avatar.name.trim().charAt(0).toUpperCase()
            color: "#f2f2f2"
            font.family: avatar.fontFamily
            font.weight: Font.Light
            font.pixelSize: Math.round(disc.height * 0.44)
            renderType: Text.CurveRendering
        }
    }

    Image {
        id: picture
        anchors.fill: parent
        source: avatar.hasPicture ? avatar.source : ""
        sourceSize: Qt.size(Math.round(width * 2), Math.round(height * 2))
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: false
    }

    Item {
        id: mask
        anchors.fill: parent
        layer.enabled: true
        layer.smooth: true
        visible: false

        Rectangle {
            anchors.fill: parent
            radius: width / 2
        }
    }

    MultiEffect {
        anchors.fill: parent
        visible: avatar.pictureReady
        source: picture
        autoPaddingEnabled: false
        maskEnabled: true
        maskSource: mask
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1
    }

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: "transparent"
        border.width: Math.max(1, Math.round(width / 64))
        border.color: avatar.ringColor
    }
}
