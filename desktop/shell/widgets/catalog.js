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

// Placement grid. A widget covers whole cells, drawn with an empty border inside them, so that
// widgets line up and two of them can never cover each other. Cells are in logical pixels.
const CELL = 24;
const GUTTER = 6;
const EDGE = 12;

function grid(width, height) {
    const cols = Math.max(1, Math.floor((width - 2 * EDGE) / CELL));
    const rows = Math.max(1, Math.floor((height - 2 * EDGE) / CELL));
    return { cols: cols, rows: rows, x: Math.round((width - cols * CELL) / 2), y: Math.round((height - rows * CELL) / 2) };
}

function toPixels(g, c) {
    return { x: g.x + c.col * CELL + GUTTER, y: g.y + c.row * CELL + GUTTER, width: c.cols * CELL - 2 * GUTTER, height: c.rows * CELL - 2 * GUTTER };
}

function toCells(g, r) {
    return {
        col: Math.round((r.x - GUTTER - g.x) / CELL), row: Math.round((r.y - GUTTER - g.y) / CELL),
        cols: Math.max(1, Math.round((r.width + 2 * GUTTER) / CELL)), rows: Math.max(1, Math.round((r.height + 2 * GUTTER) / CELL))
    };
}

// Smallest number of cells in which a widget of that kind can still draw.
function least(g, k) {
    const px = k ? k.least : [80, 40];
    return { cols: Math.min(g.cols, Math.ceil((px[0] + 2 * GUTTER) / CELL)), rows: Math.min(g.rows, Math.ceil((px[1] + 2 * GUTTER) / CELL)) };
}

// Default size of a kind on a screen: the 1920x1080 size, scaled, never below the least size.
function defaultCells(g, k, width, height) {
    const scale = Math.min(width / 1920, height / 1080);
    const min = least(g, k);
    const size = k ? k.size : [240, 140];
    return {
        col: 0, row: 0,
        cols: Math.min(g.cols, Math.max(min.cols, Math.round((size[0] * scale + 2 * GUTTER) / CELL))),
        rows: Math.min(g.rows, Math.max(min.rows, Math.round((size[1] * scale + 2 * GUTTER) / CELL)))
    };
}

// Inside the grid and not smaller than `min`.
function clamp(g, c, min) {
    const cols = Math.min(g.cols, Math.max(min ? min.cols : 1, Math.round(c.cols)));
    const rows = Math.min(g.rows, Math.max(min ? min.rows : 1, Math.round(c.rows)));
    return {
        col: Math.max(0, Math.min(g.cols - cols, Math.round(c.col))), row: Math.max(0, Math.min(g.rows - rows, Math.round(c.row))),
        cols: cols, rows: rows
    };
}

function overlaps(a, b) {
    return a.col < b.col + b.cols && b.col < a.col + a.cols && a.row < b.row + b.rows && b.row < a.row + a.rows;
}

function fits(g, c, taken) {
    return c.col >= 0 && c.row >= 0 && c.col + c.cols <= g.cols && c.row + c.rows <= g.rows && !taken.some(t => overlaps(c, t));
}

// Free place of that size closest to where the box is, or null when the screen is full.
function nearest(g, c, taken) {
    let best = null;
    let distance = Infinity;
    for (let row = 0; row + c.rows <= g.rows; row++) {
        for (let col = 0; col + c.cols <= g.cols; col++) {
            const d = (col - c.col) * (col - c.col) + (row - c.row) * (row - c.row);
            if (d < distance && fits(g, { col: col, row: row, cols: c.cols, rows: c.rows }, taken)) {
                best = { col: col, row: row, cols: c.cols, rows: c.rows };
                distance = d;
            }
        }
    }
    return best;
}

// Nearest free place, shrinking the box towards `min` when it fits nowhere at its size.
function settle(g, c, min, taken) {
    let box = clamp(g, c, min);
    if (fits(g, box, taken))
        return box;
    for (;;) {
        const found = nearest(g, box, taken);
        if (found)
            return found;
        if (box.cols <= min.cols && box.rows <= min.rows)
            return null;
        if (box.rows > min.rows && (box.cols <= min.cols || box.rows / min.rows >= box.cols / min.cols))
            box = { col: box.col, row: box.row, cols: box.cols, rows: box.rows - 1 };
        else
            box = { col: box.col, row: box.row, cols: box.cols - 1, rows: box.rows };
    }
}

// Places boxes in order of priority: each one keeps its place when it is free, otherwise it
// moves to the nearest free place. `wanted` is a list of { cells, least }; `blocked` are cells no
// widget may cover. A box that fits nowhere gives null.
function resolve(g, wanted, blocked) {
    const taken = (blocked || []).slice();
    return wanted.map(w => {
        const box = settle(g, w.cells, w.least, taken);
        if (box)
            taken.push(box);
        return box;
    });
}

// Tidy arrangement: column after column from the right edge, each widget at the top of the
// rightmost column where it fits, keeping its size when possible.
function arrange(g, wanted, blocked) {
    const taken = (blocked || []).slice();
    return wanted.map(w => {
        const size = clamp(g, w.cells, w.least);
        let box = null;
        for (let col = g.cols - size.cols; col >= 0 && !box; col--) {
            for (let row = 0; row + size.rows <= g.rows; row++) {
                const c = { col: col, row: row, cols: size.cols, rows: size.rows };
                if (fits(g, c, taken)) {
                    box = c;
                    break;
                }
            }
        }
        box = box || settle(g, size, w.least, taken);
        if (box)
            taken.push(box);
        return box;
    });
}

// Moves the edges of `start` towards those of `target` one cell at a time, stopping each edge at
// the first cell that is taken. Used to resize without covering a neighbour.
function stretch(g, start, target, taken) {
    let box = { col: start.col, row: start.row, cols: start.cols, rows: start.rows };
    const step = (edge, goal) => {
        for (let i = 0; i < 400; i++) {
            const now = edge === "left" ? box.col : edge === "right" ? box.col + box.cols : edge === "top" ? box.row : box.row + box.rows;
            if (now === goal)
                return;
            const d = goal > now ? 1 : -1;
            const next = edge === "left" ? { col: box.col + d, row: box.row, cols: box.cols - d, rows: box.rows }
                : edge === "right" ? { col: box.col, row: box.row, cols: box.cols + d, rows: box.rows }
                : edge === "top" ? { col: box.col, row: box.row + d, cols: box.cols, rows: box.rows - d }
                : { col: box.col, row: box.row, cols: box.cols, rows: box.rows + d };
            if (next.cols < 1 || next.rows < 1 || !fits(g, next, taken))
                return;
            box = next;
        }
    };
    step("left", target.col);
    step("right", target.col + target.cols);
    step("top", target.row);
    step("bottom", target.row + target.rows);
    return box;
}

// First free place along a direction, starting one step away from the box; null when there is none.
function slide(g, c, dc, dr, taken) {
    for (let n = 1; ; n++) {
        const next = { col: c.col + dc * n, row: c.row + dr * n, cols: c.cols, rows: c.rows };
        if (next.col < 0 || next.row < 0 || next.col + next.cols > g.cols || next.row + next.rows > g.rows)
            return null;
        if (fits(g, next, taken))
            return next;
    }
}
