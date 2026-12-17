.pragma library

// Desktop widgets. `id` is the identifier stored in the graphics profile ("shell.widgets"),
// `size` the default size in pixels on a 1920x1080 screen. `interactive` widgets take clicks,
// the others let them through to the desktop.
const GROUPS = ["Temps", "Système", "Stockage et réseau", "Sécurité", "Bureau"];

const KINDS = [
    { id: "clock-big", file: "ClockBig", group: 0, name: "Horloge pixel", icon: "clock", size: [520, 230], least: [160, 60], options: [
        { key: "seconds", name: "Secondes", type: "bool", value: false },
        { key: "grid", name: "Pixels séparés", type: "bool", value: false },
        { key: "date", name: "Date", type: "bool", value: false }] },
    { id: "clock", file: "ClockPlain", group: 0, name: "Horloge", icon: "clock", size: [320, 150], least: [140, 60], options: [
        { key: "seconds", name: "Secondes", type: "bool", value: false },
        { key: "date", name: "Date", type: "bool", value: true }] },
    { id: "calendar", file: "Calendar", group: 0, name: "Calendrier", icon: "calendar", size: [280, 300], least: [264, 230], interactive: true },
    { id: "weather", file: "WeatherTile", group: 0, name: "Météo", icon: "cloud-sun", size: [330, 220], least: [300, 170], interactive: true, internet: true, options: [
        { key: "forecast", name: "Prévisions", type: "bool", value: true }] },

    { id: "cpu", file: "Cpu", group: 1, name: "Processeur", icon: "cpu", size: [260, 150], least: [140, 70], graph: true },
    { id: "gpu", file: "Gpu", group: 1, name: "Carte graphique", icon: "gpu", size: [260, 150], least: [140, 70], graph: true },
    { id: "ram", file: "Ram", group: 1, name: "Mémoire", icon: "ram", size: [260, 150], least: [140, 70], graph: true },
    { id: "vram", file: "Vram", group: 1, name: "Mémoire graphique", icon: "ram", size: [260, 110], least: [150, 96] },
    { id: "temperatures", file: "Temperatures", group: 1, name: "Températures", icon: "thermometer", size: [260, 180], least: [180, 80] },
    { id: "fans", file: "Fans", group: 1, name: "Ventilateurs", icon: "fan", size: [260, 140], least: [180, 80] },
    { id: "frequencies", file: "Frequencies", group: 1, name: "Fréquences", icon: "gauge", size: [260, 130], least: [180, 80] },
    { id: "power", file: "Power", group: 1, name: "Consommation", icon: "bolt", size: [260, 130], least: [180, 80] },
    { id: "battery", file: "BatteryTile", group: 1, name: "Batterie", icon: "bolt", size: [260, 110], least: [150, 96] },
    { id: "processes", file: "Processes", group: 1, name: "Processus", icon: "list", size: [330, 260], least: [220, 110] },

    { id: "storage", file: "Storage", group: 2, name: "Stockage", icon: "disk", size: [300, 150], least: [180, 80] },
    { id: "disk", file: "DiskActivity", group: 2, name: "Activité des disques", icon: "disk", size: [260, 150], least: [160, 80], graph: true },
    { id: "network", file: "Network", group: 2, name: "Débit réseau", icon: "activity", size: [260, 150], least: [160, 80], graph: true },
    { id: "connections", file: "ConnectionsTile", group: 2, name: "Connexions actives", icon: "globe", size: [380, 220], least: [260, 100] },

    { id: "firewall", file: "Firewall", group: 3, name: "Pare-feu", icon: "shield", size: [240, 92], least: [160, 64] },
    { id: "vpn", file: "Vpn", group: 3, name: "VPN", icon: "key", size: [240, 92], least: [160, 64] },
    { id: "selinux", file: "Selinux", group: 3, name: "SELinux", icon: "shield-lock", size: [240, 92], least: [160, 64] },
    { id: "updates", file: "UpdatesTile", group: 3, name: "Mises à jour", icon: "download", size: [240, 92], least: [160, 64], interactive: true },
    { id: "backup", file: "Backup", group: 3, name: "Sauvegarde", icon: "history", size: [280, 92], least: [180, 64], interactive: true },

    { id: "music", file: "Music", group: 4, name: "Musique", icon: "music", size: [420, 160], least: [330, 140], interactive: true },
    { id: "visualizer", file: "Visualizer", group: 4, name: "Visualiseur audio", icon: "music", size: [520, 180], least: [120, 40], options: [
        { key: "mirrored", name: "Barres centrées", type: "bool", value: false }] },
    { id: "workspaces", file: "WorkspacesTile", group: 4, name: "Espaces de travail", icon: "overview", size: [320, 130], least: [180, 90], interactive: true },
    { id: "shortcuts", file: "Shortcuts", group: 4, name: "Raccourcis d'applications", icon: "apps", size: [360, 110], least: [100, 108], interactive: true, options: [
        { key: "apps", name: "Applications", type: "apps", value: "" },
        { key: "labels", name: "Noms", type: "bool", value: true }] },
    { id: "notifications", file: "NotificationsTile", group: 4, name: "Notifications", icon: "bell", size: [340, 240], least: [240, 100], interactive: true },
    { id: "clipboard", file: "ClipboardTile", group: 4, name: "Presse-papiers", icon: "clipboard", size: [320, 220], least: [220, 100], interactive: true }
];

// Names accepted for compatibility with hand-written profiles.
const ALIASES = { cava: "visualizer", temperature: "temperatures", memory: "ram", calendrier: "calendar", "app-shortcuts": "shortcuts" };

const COMMON = [
    { key: "frame", name: "Cadre", type: "bool", value: true },
    { key: "opacity", name: "Opacité du fond", type: "real", value: 0.55, from: 0, to: 1 }
];
const GRAPH = { key: "graph", name: "Courbe", type: "bool", value: true };

function kind(id) {
    const name = ALIASES[id] || id;
    return KINDS.find(k => k.id === name) || null;
}

function options(entry) {
    const k = kind(entry.id);
    if (!k)
        return [];
    return [...(k.options || []), ...(k.graph ? [GRAPH] : []), ...COMMON];
}

// Value of an option of one widget entry, or its default.
function value(entry, key) {
    const config = entry.config || {};
    if (config[key] !== undefined && config[key] !== null)
        return config[key];
    const option = options(entry).find(o => o.key === key);
    return option ? option.value : undefined;
}
