pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root

    // Number of visible elements that display seconds; the clock ticks once a minute otherwise.
    property int secondUsers: 0
    readonly property date now: clock.date
    readonly property var locale: Qt.locale("fr_FR")
    readonly property string time: Qt.formatTime(now, "HH:mm")
    readonly property string seconds: Qt.formatTime(now, "ss")
    readonly property string shortDate: capital(now.toLocaleDateString(locale, "ddd d MMM"))
    readonly property string longDate: capital(now.toLocaleDateString(locale, "dddd d MMMM yyyy"))

    function capital(text: string): string {
        return text.charAt(0).toUpperCase() + text.slice(1);
    }

    function ago(stamp: real): string {
        const s = Math.max(0, (now.getTime() - stamp) / 1000);
        if (s < 60)
            return "à l'instant";
        if (s < 3600)
            return "il y a " + Math.floor(s / 60) + " min";
        if (s < 86400)
            return "il y a " + Math.floor(s / 3600) + " h";
        return new Date(stamp).toLocaleDateString(locale, "d MMM");
    }

    // Accepts ISO 8601 text and returns a readable French date.
    function stamp(text: string): string {
        const d = new Date(text);
        return isNaN(d.getTime()) ? text : capital(d.toLocaleDateString(locale, "ddd d MMM yyyy")) + ", " + Qt.formatTime(d, "HH:mm");
    }

    SystemClock {
        id: clock

        precision: root.secondUsers > 0 ? SystemClock.Seconds : SystemClock.Minutes
    }
}
