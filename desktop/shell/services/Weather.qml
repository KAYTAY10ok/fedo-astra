pragma Singleton
import QtQuick
import Quickshell

// Optional Internet service, disabled until the user types a city and turns it on.
// Only the city name and then its coordinates are sent to Open-Meteo, over HTTPS.
Singleton {
    id: root

    readonly property bool enabled: Prefs.get("weatherEnabled")
    readonly property var place: Prefs.get("weatherPlace")
    property int users: 0
    property var now: null
    property var days: []
    property string error: ""
    property bool loading: false
    property real fetchedAt: 0

    function describe(code: int): var {
        if (code === 0)
            return { text: "Ciel dégagé", icon: "sun" };
        if (code <= 2)
            return { text: "Peu nuageux", icon: "cloud-sun" };
        if (code === 3)
            return { text: "Couvert", icon: "cloud" };
        if (code === 45 || code === 48)
            return { text: "Brouillard", icon: "fog" };
        if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82))
            return { text: code <= 57 ? "Bruine" : "Pluie", icon: "rain" };
        if ((code >= 71 && code <= 77) || code === 85 || code === 86)
            return { text: "Neige", icon: "snow" };
        return { text: "Orage", icon: "storm" };
    }

    function request(url: string, callback: var): void {
        const xhr = new XMLHttpRequest();
        loading = true;
        xhr.onreadystatechange = () => {
            if (xhr.readyState !== XMLHttpRequest.DONE)
                return;
            loading = false;
            if (xhr.status !== 200) {
                error = xhr.status === 0 ? "Service injoignable" : "Le service a répondu " + xhr.status;
                return;
            }
            try {
                callback(JSON.parse(xhr.responseText));
            } catch (e) {
                error = "Réponse météo illisible";
            }
        };
        xhr.open("GET", url);
        xhr.send();
    }

    function enable(city: string): void {
        const name = city.trim();
        if (!name)
            return;
        error = "";
        request("https://geocoding-api.open-meteo.com/v1/search?count=1&language=fr&format=json&name=" + encodeURIComponent(name), data => {
            const hit = data.results ? data.results[0] : null;
            if (!hit) {
                error = "Ville introuvable";
                return;
            }
            Prefs.set("weatherPlace", { name: hit.name, country: hit.country || "", lat: hit.latitude, lon: hit.longitude });
            Prefs.set("weatherEnabled", true);
            fetch();
        });
    }

    function disable(): void {
        Prefs.set("weatherEnabled", false);
        now = null;
        days = [];
        error = "";
    }

    function fetch(): void {
        if (!enabled || !place || loading)
            return;
        error = "";
        request("https://api.open-meteo.com/v1/forecast?latitude=" + place.lat + "&longitude=" + place.lon + "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min&forecast_days=5&timezone=auto", data => {
            now = {
                temperature: Math.round(data.current.temperature_2m),
                feels: Math.round(data.current.apparent_temperature),
                humidity: data.current.relative_humidity_2m,
                wind: Math.round(data.current.wind_speed_10m),
                sky: describe(data.current.weather_code)
            };
            days = data.daily.time.map((d, i) => ({
                date: d,
                max: Math.round(data.daily.temperature_2m_max[i]),
                min: Math.round(data.daily.temperature_2m_min[i]),
                sky: describe(data.daily.weather_code[i])
            }));
            fetchedAt = Date.now();
        });
    }

    onUsersChanged: {
        if (users > 0 && Date.now() - fetchedAt > 900000)
            fetch();
    }

    Timer {
        interval: 1800000
        repeat: true
        running: root.enabled && root.users > 0
        onTriggered: root.fetch()
    }
}
