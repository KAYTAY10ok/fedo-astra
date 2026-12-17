pragma ComponentBehavior: Bound
import QtQuick
import Qt.labs.folderlistmodel
import qs.services
import qs.components

// Current user picture, the pictures shipped with the system, and any image of the user.
Row {
    id: root

    property string detail: ""

    function choose(path: string): void {
        Cli.noctis(["brand", "set-avatar", path], result => {
            if (!result.ok)
                return;
            const warnings = result.data.warnings || [];
            if (warnings.length > 0)
                Toasts.info("Photo remplacée", warnings.join("\n"));
            Brand.reloadFace();
        }, { key: "avatar", title: "Photo non remplacée" });
    }

    spacing: 24

    Avatar {
        id: face

        width: 96
        height: 96
    }

    Column {
        anchors.verticalCenter: parent.verticalCenter
        width: root.width - face.width - root.spacing
        spacing: 14

        Column {
            width: parent.width
            spacing: 3

            Txt {
                width: parent.width
                kind: "heading"
                text: Brand.fullName || Brand.user
            }

            Txt {
                width: parent.width
                visible: root.detail !== ""
                wrapMode: Text.Wrap
                kind: "caption"
                text: root.detail
            }
        }

        Flow {
            width: parent.width
            spacing: 10

            Repeater {
                model: shipped

                Cover {
                    id: choice

                    required property string filePath

                    width: 38
                    height: 38
                    radius: 19
                    fallback: "user"
                    source: Paths.fileUrl(filePath)
                    opacity: Cli.isBusy("avatar") ? 0.5 : 1

                    Rectangle {
                        anchors.fill: parent
                        radius: width / 2
                        color: "transparent"
                        border.width: pointer.containsMouse ? 2 : 1
                        border.color: pointer.containsMouse ? Theme.accent : Theme.lineStrong
                    }

                    MouseArea {
                        id: pointer

                        anchors.fill: parent
                        enabled: !Cli.isBusy("avatar")
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: "Photo " + Paths.baseName(choice.filePath).replace(/\.[^.]+$/, "")
                        onClicked: root.choose(choice.filePath)
                    }
                }
            }

            Btn {
                size: 38
                icon: "image"
                text: "Choisir une image"
                busy: Cli.isBusy("avatar")
                onClicked: picker.pick("Choisir votre photo", ["png", "jpg", "jpeg", "webp", "avif", "jxl"], path => root.choose(path))
            }
        }
    }

    FolderListModel {
        id: shipped

        folder: Paths.fileUrl(Paths.share + "/branding/avatars")
        nameFilters: ["*.png"]
        showDirs: false
    }

    FilePicker {
        id: picker
    }
}
