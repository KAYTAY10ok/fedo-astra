pragma Singleton
import Quickshell

Singleton {
    function bytes(value: real): string {
        const units = ["o", "Ko", "Mo", "Go", "To"];
        let i = 0;
        let v = value;
        while (v >= 1000 && i < units.length - 1) {
            v /= 1024;
            i++;
        }
        return (i === 0 || v >= 100 ? Math.round(v) : v.toFixed(1).replace(".", ",")) + " " + units[i];
    }

    function rate(value: real): string {
        return bytes(value) + "/s";
    }

    function percent(value: real): string {
        return Math.round(value * 100) + " %";
    }

    function duration(seconds: real): string {
        const m = Math.round(seconds / 60);
        return m < 60 ? m + " min" : Math.floor(m / 60) + " h " + String(m % 60).padStart(2, "0");
    }

    function track(seconds: real): string {
        const s = Math.max(0, Math.floor(seconds));
        const h = Math.floor(s / 3600);
        const rest = Math.floor(s % 3600 / 60) + ":" + String(s % 60).padStart(2, "0");
        return h > 0 ? h + ":" + rest.padStart(5, "0") : rest;
    }
}
