pragma ComponentBehavior: Bound
import QtQuick
import Qt.labs.folderlistmodel
import qs.services
import qs.components

// File chooser inside the window. `open(...)` picks an existing file, `save(...)` a new one.
Sheet {
    id: root

    property var extensions: []
    property bool saving: false
    property string folder: Paths.home
    property string selected: ""
    property string action: "Choisir"
    property var run: null
    readonly property string target: saving ? (nameField.text.trim() && !nameField.text.includes("/") ? folder + "/" + nameField.text.trim() : "") : selected

    // A file of that name is already there: the button says so.
    readonly property bool replacing: {
        if (!saving || target === "")
            return false;
        for (let i = 0; i < files.count; i++) {
            if (files.get(i, "filePath") === target)
                return true;
        }
        return false;
    }

    readonly property var places: [
        { name: "Dossier personnel", icon: "user", path: Paths.home },
        { name: "Images", icon: "image", path: pictures },
        { name: "Téléchargements", icon: "download", path: downloads },
        { name: "Documents", icon: "file", path: documents },
        { name: "Bureau", icon: "display", path: desktop },
        { name: "Supports amovibles", icon: "disk", path: "/run/media/" + Brand.user }
    ].filter(p => p.path !== "")
    property string pictures: ""
    property string downloads: ""
    property string documents: ""
    property string desktop: ""

    function pick(heading: string, filter: var, callback: var): void {
        start(heading, "", filter, callback);
        saving = false;
        action = "Choisir";
    }

    function save(heading: string, name: string, callback: var): void {
        start(heading, "", [], callback);
        saving = true;
        action = "Enregistrer";
        nameField.text = name;
        nameField.input.forceActiveFocus();
        // Typing replaces the name, not the extension.
        nameField.input.select(0, name.includes(".") ? name.lastIndexOf(".") : name.length);
    }

    function start(heading: string, text: string, filter: var, callback: var): void {
        title = heading;
        detail = text;
        extensions = filter;
        run = callback;
        selected = "";
        // The XDG directories are localised; user-dirs.dirs holds their real names.
        Files.read(Paths.configRoot + "/user-dirs.dirs", (content, error) => {
            const find = key => {
                const m = (content || "").match(new RegExp("^XDG_" + key + "_DIR=\"(.*)\"$", "m"));
                const path = m ? m[1].replace("$HOME", Paths.home) : "";
                return path === Paths.home || path === Paths.home + "/" ? "" : path;
            };
            pictures = find("PICTURES");
            downloads = find("DOWNLOAD");
            documents = find("DOCUMENTS");
            desktop = find("DESKTOP");
        });
        show();
    }

    function confirm(): void {
        if (target === "")
            return;
        const callback = run;
        const path = target;
        run = null;
        close();
        if (callback)
            callback(path);
    }

    function go(path: string): void {
        folder = path;
        selected = "";
        list.contentY = 0;
    }

    sheetWidth: 740
    sheetHeight: 540

    actions: [
        Btn {
            kind: "ghost"
            text: "Annuler"
            onClicked: root.close()
        },
        Btn {
            kind: root.replacing ? "danger" : "primary"
            text: root.replacing ? "Remplacer le fichier" : root.action
            enabled: root.target !== ""
            onClicked: root.confirm()
        }
    ]

    FolderListModel {
        id: files

        folder: Paths.fileUrl(root.folder)
        showDirsFirst: true
        showHidden: false
        showDotAndDotDot: false
        caseSensitive: false
        nameFilters: root.extensions.map(e => "*." + e)
        sortCaseSensitive: false
    }

    Column {
        id: side

        width: 196
        spacing: 2

        Repeater {
            model: root.places

            ListRow {
                required property var modelData

                width: side.width
                implicitHeight: 34
                icon: modelData.icon
                title: modelData.name
                selected: root.folder === modelData.path
                onClicked: root.go(modelData.path)
            }
        }
    }

    Item {
        id: pane

        x: side.width + 16
        width: parent.width - x
        height: parent.height

        IconButton {
            id: up

            size: 30
            icon: "up"
            tip: "Dossier parent"
            enabled: root.folder !== "/"
            onClicked: root.go(root.folder.slice(0, root.folder.lastIndexOf("/")) || "/")
        }

        Txt {
            anchors.left: up.right
            anchors.leftMargin: 8
            anchors.right: parent.right
            anchors.verticalCenter: up.verticalCenter
            elide: Text.ElideLeft
            kind: "mono"
            color: Theme.fgDim
            text: Paths.pretty(root.folder)
        }

        Rectangle {
            id: box

            y: 38
            width: parent.width
            height: parent.height - y - (root.saving ? 44 : 0)
            radius: Theme.radius
            color: Theme.card
            border.width: 1
            border.color: Theme.line

            ListView {
                id: list

                anchors.fill: parent
                anchors.margins: 5
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: files

                delegate: ListRow {
                    id: entry

                    required property string fileName
                    required property string filePath
                    required property bool fileIsDir
                    required property real fileSize
                    readonly property string extension: fileName.slice(fileName.lastIndexOf(".") + 1).toLowerCase()

                    width: list.width
                    implicitHeight: 34
                    icon: fileIsDir ? "folder" : Wallpapers.isVideo(fileName) ? "video" : Wallpapers.isSupported(fileName) || extension === "svg" ? "image" : "file"
                    iconColor: fileIsDir ? Theme.fg : Theme.fgDim
                    title: fileName
                    selected: !fileIsDir && root.selected === filePath
                    onClicked: {
                        if (fileIsDir) {
                            root.go(filePath);
                        } else if (root.saving) {
                            nameField.text = fileName;
                        } else if (root.selected === filePath) {
                            root.confirm();
                        } else {
                            root.selected = filePath;
                        }
                    }

                    Txt {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: !entry.fileIsDir
                        kind: "caption"
                        text: Units.bytes(entry.fileSize)
                    }
                }
            }

            Empty {
                anchors.centerIn: parent
                visible: files.status === FolderListModel.Ready && files.count === 0
                icon: "folder"
                text: root.extensions.length > 0 ? "Aucun fichier compatible ici" : "Dossier vide"
                detail: root.extensions.length > 0 ? "Formats acceptés : " + root.extensions.join(", ") : ""
            }
        }

        Field {
            id: nameField

            visible: root.saving
            anchors.bottom: parent.bottom
            width: parent.width
            placeholder: "Nom du fichier"
            onAccepted: root.confirm()
        }
    }
}
