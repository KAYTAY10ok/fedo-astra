pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// One-shot asynchronous file access for code that does not need a permanent FileView.
Singleton {
    id: root

    // callback(text or null, errorText)
    function read(path: string, callback: var): void {
        reader.createObject(root, { target: path, callback: callback });
    }

    // callback(ok, errorText); the write is atomic.
    function write(path: string, text: string, callback: var): void {
        writer.createObject(root, { target: path, content: text, callback: callback });
    }

    function readJson(path: string, callback: var): void {
        read(path, (text, error) => {
            let value = null;
            if (text !== null) {
                try {
                    value = JSON.parse(text);
                } catch (e) {
                    error = "JSON invalide dans " + path;
                }
            }
            callback(value, error);
        });
    }

    Component {
        id: reader

        FileView {
            id: view

            property string target
            property var callback

            function finish(text: var, error: string): void {
                const cb = callback;
                callback = null;
                if (cb)
                    cb(text, error);
                destroy();
            }

            path: target
            printErrors: false
            onLoaded: finish(text(), "")
            onLoadFailed: error => finish(null, FileViewError.toString(error))
        }
    }

    Component {
        id: writer

        FileView {
            id: view

            property string target
            property string content
            property var callback

            function finish(ok: bool, error: string): void {
                const cb = callback;
                callback = null;
                if (cb)
                    cb(ok, error);
                destroy();
            }

            path: target
            preload: false
            atomicWrites: true
            printErrors: false
            onSaved: finish(true, "")
            onSaveFailed: error => finish(false, FileViewError.toString(error))
            Component.onCompleted: setText(content)
        }
    }
}
