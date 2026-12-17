pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Notifications

// Desktop notification server. `items` is the history shown in the notification centre;
// entries keep a reference to the live notification while it is shown or kept in the history.
// Any notification that leaves both is expired, so that its sender is told and its memory freed.
Singleton {
    id: root

    readonly property bool dnd: Prefs.get("dnd")
    property var items: []
    property var popups: []
    property int serial: 0
    property bool restored: false
    property var pending: ({})
    readonly property int unread: items.filter(i => !i.read).length
    readonly property int limit: 60
    readonly property int shown: 4

    function setDnd(on: bool): void {
        Prefs.set("dnd", on);
        if (on)
            setPopups(popups.filter(i => i.critical));
    }

    function find(key: string): var {
        return items.find(i => i.key === key) || popups.find(i => i.key === key) || null;
    }

    function hidePopup(key: string): void {
        setPopups(popups.filter(i => i.key !== key));
    }

    function clearPopups(): void {
        setPopups([]);
    }

    function setPopups(next: var): void {
        const old = popups;
        popups = next;
        release(old);
    }

    function setItems(next: var): void {
        const old = items;
        items = next;
        release(old);
    }

    // Expires the live notifications that are neither shown nor kept any more.
    function release(old: var): void {
        for (const entry of old) {
            if (entry.live && !items.some(i => i.key === entry.key) && !popups.some(i => i.key === entry.key))
                entry.live.expire();
        }
    }

    function dismiss(key: string): void {
        const entry = find(key);
        popups = popups.filter(i => i.key !== key);
        items = items.filter(i => i.key !== key);
        if (entry && entry.live)
            entry.live.dismiss();
        store.restart();
    }

    function clear(): void {
        const old = [...items, ...popups];
        items = [];
        popups = [];
        for (const entry of old) {
            if (entry.live)
                entry.live.dismiss();
        }
        store.restart();
    }

    function markRead(): void {
        if (unread > 0)
            items = items.map(i => Object.assign(i, { read: true }));
    }

    function invoke(entry: var, action: var): void {
        const resident = entry.live && entry.live.resident;
        action.invoke();
        if (!resident)
            dismiss(entry.key);
    }

    // Activating the body runs the "default" action when the sender provides one.
    function activate(entry: var): bool {
        const action = entry.live ? entry.live.actions.find(a => a.identifier === "default") : null;
        if (!action)
            return false;
        invoke(entry, action);
        return true;
    }

    // The sender closed it, or it was expired: only plain data is kept.
    function detach(key: string): void {
        const plainData = i => i.key === key ? Object.assign({}, i, { live: null, image: String(i.image || "").startsWith("image://icon/") ? i.image : "" }) : i;
        popups = popups.filter(i => i.key !== key);
        items = items.map(plainData);
    }

    // Bodies are shown as plain text: the tags of the specification are stripped, anything else
    // between < and > is text. Summaries never carry markup.
    function plain(text: string): string {
        return text.replace(/<br\s*\/?>/gi, "\n").replace(/<\/?(b|i|u|a|img)(\s[^>]*)?\/?>/gi, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, "\"").replace(/&apos;|&#39;/g, "'").replace(/&amp;/g, "&").trim();
    }

    function snapshot(n: var, key: string): var {
        return {
            key: key,
            live: n,
            app: n.appName || "Application",
            icon: n.appIcon || (n.desktopEntry ? n.desktopEntry : ""),
            image: n.image,
            summary: n.summary.trim(),
            body: plain(n.body),
            critical: n.urgency === NotificationUrgency.Critical,
            low: n.urgency === NotificationUrgency.Low,
            transient: n.transient,
            time: Date.now(),
            read: false
        };
    }

    function place(entry: var): void {
        const others = i => i.key !== entry.key;
        const nextItems = entry.transient ? items.filter(others) : [entry, ...items.filter(others)].slice(0, limit);
        const nextPopups = !dnd || entry.critical ? [entry, ...popups.filter(others)].slice(0, shown) : popups.filter(others);
        const old = [...items, ...popups];
        items = nextItems;
        popups = nextPopups;
        release(old);
        if (!items.some(i => i.key === entry.key) && !popups.some(i => i.key === entry.key))
            entry.live.expire();
        store.restart();
    }

    function receive(n: var): void {
        n.tracked = true;
        const replaced = items.find(i => i.live && i.live.id === n.id) || popups.find(i => i.live && i.live.id === n.id);
        const key = replaced ? replaced.key : Date.now() + "-" + serial++;
        n.closed.connect(() => root.detach(key));
        // A replacement (replaces_id) updates the same object instead of sending a new one.
        const renew = () => root.renew(key);
        for (const changed of [n.summaryChanged, n.bodyChanged, n.imageChanged, n.appIconChanged, n.urgencyChanged, n.actionsChanged])
            changed.connect(renew);
        place(snapshot(n, key));
    }

    // Several properties change at once on a replacement: rebuild the entry once.
    function renew(key: string): void {
        if (pending[key])
            return;
        pending[key] = true;
        Qt.callLater(() => {
            delete root.pending[key];
            const old = root.find(key);
            if (old && old.live)
                root.place(root.snapshot(old.live, key));
        });
    }

    NotificationServer {
        keepOnReload: true
        persistenceSupported: true
        bodySupported: true
        bodyMarkupSupported: false
        actionsSupported: true
        imageSupported: true
        onNotification: n => root.receive(n)
    }

    Timer {
        id: store

        interval: 800
        onTriggered: {
            const kept = root.items.slice(0, 40).map(i => ({
                key: i.key, app: i.app, icon: i.icon, image: "", summary: i.summary, body: i.body, critical: i.critical, low: i.low, time: i.time, read: i.read
            }));
            file.setText(JSON.stringify(kept));
        }
    }

    FileView {
        id: file

        path: Paths.state + "/notifications.json"
        atomicWrites: true
        printErrors: false
        onLoaded: {
            if (root.restored)
                return;
            root.restored = true;
            try {
                root.items = [...root.items, ...JSON.parse(text()).map(i => Object.assign(i, { live: null }))].slice(0, root.limit);
            } catch (e) {
                console.warn("notifications.json is not valid JSON");
            }
        }
        onLoadFailed: root.restored = true
    }
}
