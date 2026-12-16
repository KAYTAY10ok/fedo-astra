pragma Singleton
import QtQuick
import Quickshell

// Still pictures are decoded at thumbnail size by Qt; videos need one frame from ffmpeg, cached on disk.
Singleton {
    id: root

    property var ready: ({})
    property var asked: ({})

    function urlFor(path: string, video: bool): string {
        if (!video)
            return Paths.fileUrl(path);
        if (!asked[path])
            Qt.callLater(extract, path);
        return ready[path] || "";
    }

    function extract(path: string): void {
        if (asked[path])
            return;
        asked[path] = true;
        const target = Paths.cache + "/thumb-" + Qt.md5(path) + ".jpg";
        const script = "[ -s \"$2\" ] && [ \"$2\" -nt \"$1\" ] || ffmpeg -nostdin -loglevel error -y -ss 1 -i \"$1\" -frames:v 1 -vf scale=-2:400 \"$2\"";
        Cli.exec(["sh", "-c", script, "sh", path, target], result => {
            if (!result.ok)
                return;
            const next = Object.assign({}, ready);
            next[path] = Paths.fileUrl(target);
            ready = next;
        }, null);
    }
}
