pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property var conf: ({})
    property int faceRevision: 0

    readonly property string name: conf.NAME || "Noctis"
    readonly property string tagline: conf.TAGLINE || ""
    readonly property string logo: conf.LOGO_SVG || ""
    readonly property string user: Quickshell.env("USER") || Paths.baseName(Paths.home)
    property string fullName: ""
    readonly property string facePath: Paths.home + "/.face.icon"
    property bool hasFace: false

    function reloadFace(): void {
        face.reload();
    }

    function parse(text: string): var {
        const result = {};
        for (const line of text.split("\n")) {
            const m = line.match(/^\s*([A-Z_]+)=(.*)$/);
            if (m)
                result[m[1]] = m[2].trim().replace(/^(["'])(.*)\1$/, "$2");
        }
        return result;
    }

    FileView {
        path: Paths.etc + "/branding.conf"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.conf = root.parse(text())
    }

    FileView {
        id: face

        path: root.facePath
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: {
            root.hasFace = true;
            root.faceRevision++;
        }
        onLoadFailed: root.hasFace = false
    }

    FileView {
        path: "/etc/passwd"
        printErrors: false
        onLoaded: {
            const line = text().split("\n").find(l => l.startsWith(root.user + ":"));
            root.fullName = line ? line.split(":")[4].split(",")[0] : "";
        }
    }
}
