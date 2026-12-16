pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

// Reads /proc and /sys. Nothing runs unless a visible element holds a reference on a topic,
// and everything is driven by a single timer that follows monitor_refresh_ms.
Singleton {
    id: root

    readonly property int historyLength: 60

    property var users: ({})
    property bool probed: false
    property var hw: ({ temps: [], fans: [], powers: [], nics: [], gpu: null })

    property real cpu: 0
    property var cpuCores: []
    property var cpuHistory: []
    property string cpuModel: ""
    property real cpuMhz: 0
    property real cpuMhzMax: 0
    property var loadAverage: [0, 0, 0]

    property real memTotal: 0
    property real memUsed: 0
    property real memCached: 0
    property real memAvailable: 0
    property real swapTotal: 0
    property real swapUsed: 0
    property var memHistory: []
    readonly property real mem: memTotal > 0 ? memUsed / memTotal : 0

    property var temps: []
    property var fans: []
    property var powers: []
    readonly property var cpuTemp: temps.find(t => t.cpu) || temps[0] || null

    // null when no GPU exposes its counters.
    property var gpu: null
    property var gpuHistory: []

    property real netDown: 0
    property real netUp: 0
    property var netDownHistory: []
    property var netUpHistory: []

    property real diskRead: 0
    property real diskWrite: 0
    property var diskReadHistory: []
    property var diskWriteHistory: []
    property var mounts: []

    property var processes: []
    property real uptime: 0

    property var last: ({})
    property int ticks: 0

    readonly property bool active: Object.keys(users).length > 0

    function acquire(topics: var): void {
        const next = Object.assign({}, users);
        for (const t of topics)
            next[t] = (next[t] || 0) + 1;
        const wasActive = active;
        users = next;
        if (!probed) {
            probed = true;
            probe.running = true;
        }
        if (wasActive)
            refresh(topics);
    }

    function release(topics: var): void {
        const next = Object.assign({}, users);
        for (const t of topics) {
            next[t] = (next[t] || 1) - 1;
            if (next[t] <= 0)
                delete next[t];
        }
        users = next;
    }

    function wants(topic: string): bool {
        return users[topic] > 0;
    }

    function push(history: var, value: real): var {
        const next = history.slice(-(historyLength - 1));
        next.push(value);
        return next;
    }

    function refresh(only: var): void {
        const on = t => wants(t) && (!only || only.includes(t));
        if (on("cpu")) {
            stat.reload();
            load.reload();
        }
        if (on("freq"))
            cpuinfo.reload();
        if (on("mem"))
            meminfo.reload();
        if (on("net"))
            netdev.reload();
        if (on("disk"))
            diskstats.reload();
        if (on("uptime"))
            uptimeFile.reload();
        if (on("procs") && !procScan.running)
            procScan.running = true;
        if (on("storage") && !df.running && (only || ticks % Math.ceil(60000 / tick.interval) === 0))
            df.running = true;
        if (on("temp"))
            temps = readSensors(tempFiles);
        if (on("fan"))
            fans = readSensors(fanFiles);
        if (on("power"))
            powers = readSensors(powerFiles);
        if (on("gpu") && hw.gpu && hw.gpu.kind === "amdgpu")
            collectGpu(readSensors(gpuFiles));
    }

    function readSensors(variants: var): var {
        const values = [];
        for (const view of variants.instances) {
            const raw = parseFloat(view.text());
            if (!isNaN(raw))
                values.push(Object.assign({}, view.modelData, { value: raw / view.modelData.scale }));
            view.reload();
        }
        return values;
    }

    function collectGpu(values: var): void {
        const read = key => {
            const entry = values.find(v => v.key === key);
            return entry ? entry.value : null;
        };
        setGpu({
            name: hw.gpu.name,
            usage: read("busy"),
            vramUsed: read("vramUsed"),
            vramTotal: read("vramTotal"),
            temp: read("temp"),
            power: read("power"),
            clock: null
        });
    }

    function setGpu(value: var): void {
        gpu = value;
        if (value.usage !== null)
            gpuHistory = push(gpuHistory, value.usage);
    }

    function parseStat(text: string): void {
        const rows = text.split("\n").filter(l => l.startsWith("cpu"));
        const first = last.cpu0 === undefined;
        const usage = rows.map((line, i) => {
            const n = line.split(/\s+/).slice(1).map(Number);
            const idle = n[3] + n[4];
            const total = n.slice(0, 8).reduce((a, b) => a + b, 0);
            const prev = last["cpu" + i];
            last["cpu" + i] = { idle: idle, total: total };
            return prev && total > prev.total ? Math.max(0, 1 - (idle - prev.idle) / (total - prev.total)) : 0;
        });
        cpu = usage[0] || 0;
        cpuCores = usage.slice(1);
        if (!first)
            cpuHistory = push(cpuHistory, cpu);
    }

    function parseMem(text: string): void {
        const v = {};
        for (const line of text.split("\n")) {
            const m = line.match(/^(\w+):\s+(\d+)/);
            if (m)
                v[m[1]] = Number(m[2]) * 1024;
        }
        memTotal = v.MemTotal || 0;
        memAvailable = v.MemAvailable || 0;
        memUsed = memTotal - memAvailable;
        memCached = (v.Cached || 0) + (v.Buffers || 0);
        swapTotal = v.SwapTotal || 0;
        swapUsed = swapTotal - (v.SwapFree || 0);
        memHistory = push(memHistory, mem);
    }

    // Per-second rates between two samples of monotonically growing counters.
    function rates(key: string, values: var): var {
        const now = Date.now();
        const prev = last[key];
        last[key] = { at: now, values: values };
        if (!prev || now <= prev.at)
            return values.map(() => 0);
        return values.map((v, i) => Math.max(0, (v - prev.values[i]) * 1000 / (now - prev.at)));
    }

    function parseNet(text: string): void {
        let down = 0;
        let up = 0;
        for (const line of text.split("\n").slice(2)) {
            const m = line.trim().match(/^([^:]+):\s*(.*)$/);
            if (!m || m[1] === "lo" || (hw.nics.length > 0 && !hw.nics.includes(m[1])))
                continue;
            const n = m[2].split(/\s+/).map(Number);
            down += n[0];
            up += n[8];
        }
        const r = rates("net", [down, up]);
        netDown = r[0];
        netUp = r[1];
        netDownHistory = push(netDownHistory, netDown);
        netUpHistory = push(netUpHistory, netUp);
    }

    function parseDisk(text: string): void {
        let read = 0;
        let written = 0;
        for (const line of text.split("\n")) {
            const f = line.trim().split(/\s+/);
            if (!/^(sd[a-z]+|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)$/.test(f[2] || ""))
                continue;
            read += Number(f[5]) * 512;
            written += Number(f[9]) * 512;
        }
        const r = rates("disk", [read, written]);
        diskRead = r[0];
        diskWrite = r[1];
        diskReadHistory = push(diskReadHistory, diskRead);
        diskWriteHistory = push(diskWriteHistory, diskWrite);
    }

    function parseProcesses(text: string): void {
        const now = Date.now();
        const prev = last.procs || { at: 0, ticks: {} };
        const seconds = (now - prev.at) / 1000;
        const current = {};
        const rows = [];
        for (const line of text.split("\n")) {
            const open = line.indexOf("(");
            const close = line.lastIndexOf(")");
            if (open < 0 || close < 0)
                continue;
            const pid = line.slice(0, open).trim();
            const f = line.slice(close + 2).split(" ");
            const used = Number(f[11]) + Number(f[12]);
            const before = prev.ticks[pid];
            current[pid] = used;
            rows.push({
                pid: pid,
                name: line.slice(open + 1, close),
                // USER_HZ is 100 on every architecture Fedora supports.
                cpu: before === undefined || seconds <= 0 ? 0 : (used - before) / 100 / seconds,
                rss: Number(f[21]) * 4096
            });
        }
        last.procs = { at: now, ticks: current };
        rows.sort((a, b) => b.cpu - a.cpu || b.rss - a.rss);
        processes = rows.slice(0, 24);
    }

    function parseProbe(text: string): void {
        const found = { temps: [], fans: [], powers: [], nics: [], gpu: null };
        const scales = { busy: 100, vramUsed: 1, vramTotal: 1, temp: 1000, power: 1e6 };
        for (const line of text.split("\n")) {
            const f = line.split("|");
            if (f[0] === "temp")
                found.temps.push({ name: f[1], path: f[2], scale: 1000, cpu: /^(coretemp|k10temp|zenpower)/.test(f[1]) });
            else if (f[0] === "fan")
                found.fans.push({ name: f[1], path: f[2], scale: 1 });
            else if (f[0] === "power")
                found.powers.push({ name: f[1], path: f[2], scale: 1e6 });
            else if (f[0] === "nic")
                found.nics.push(f[1]);
            else if (f[0] === "gpu")
                found.gpu = { kind: f[1], name: f[2], files: [] };
            else if (f[0] === "gpufile")
                found.gpu.files.push({ key: f[1], path: f[2], scale: scales[f[1]] });
        }
        hw = found;
    }

    Timer {
        id: tick

        interval: ShellState.refreshMs
        running: root.active
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            root.refresh(null);
            root.ticks++;
        }
        onRunningChanged: {
            if (running)
                root.ticks = 0;
        }
    }

    component ProcFile: FileView {
        printErrors: false
    }

    component SensorFile: FileView {
        required property var modelData

        path: modelData.path
        printErrors: false
    }

    ProcFile {
        id: stat

        path: "/proc/stat"
        onLoaded: root.parseStat(text())
    }

    ProcFile {
        id: load

        path: "/proc/loadavg"
        onLoaded: root.loadAverage = text().split(" ").slice(0, 3).map(Number)
    }

    ProcFile {
        id: cpuinfo

        path: "/proc/cpuinfo"
        onLoaded: {
            const content = text();
            const mhz = (content.match(/^cpu MHz\s*:\s*[\d.]+/gm) || []).map(l => parseFloat(l.split(":")[1]));
            const model = content.match(/^model name\s*:\s*(.+)$/m);
            root.cpuModel = model ? model[1].replace(/\((R|TM)\)|CPU|Processor|@.*$/g, "").replace(/\s+/g, " ").trim() : "";
            root.cpuMhz = mhz.length ? mhz.reduce((a, b) => a + b, 0) / mhz.length : 0;
            root.cpuMhzMax = mhz.length ? Math.max(...mhz) : 0;
        }
    }

    ProcFile {
        id: meminfo

        path: "/proc/meminfo"
        onLoaded: root.parseMem(text())
    }

    ProcFile {
        id: netdev

        path: "/proc/net/dev"
        onLoaded: root.parseNet(text())
    }

    ProcFile {
        id: diskstats

        path: "/proc/diskstats"
        onLoaded: root.parseDisk(text())
    }

    ProcFile {
        id: uptimeFile

        path: "/proc/uptime"
        onLoaded: root.uptime = parseFloat(text())
    }

    Variants {
        id: tempFiles

        model: root.wants("temp") ? root.hw.temps : []

        SensorFile {}
    }

    Variants {
        id: fanFiles

        model: root.wants("fan") ? root.hw.fans : []

        SensorFile {}
    }

    Variants {
        id: powerFiles

        model: root.wants("power") ? root.hw.powers : []

        SensorFile {}
    }

    Variants {
        id: gpuFiles

        model: root.wants("gpu") && root.hw.gpu ? root.hw.gpu.files : []

        SensorFile {}
    }

    // The NVIDIA driver has no sysfs counters; nvidia-smi streams them while somebody looks.
    Process {
        command: ["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,clocks.gr", "--format=csv,noheader,nounits", "-lms", String(ShellState.refreshMs)]
        running: root.wants("gpu") && root.hw.gpu !== null && root.hw.gpu.kind === "nvidia"
        stdout: SplitParser {
            onRead: line => {
                const f = line.split(",").map(s => s.trim());
                const num = i => isNaN(parseFloat(f[i])) ? null : parseFloat(f[i]);
                if (f.length < 7)
                    return;
                root.setGpu({
                    name: f[0],
                    usage: num(1) === null ? null : num(1) / 100,
                    vramUsed: num(2) === null ? null : num(2) * 1048576,
                    vramTotal: num(3) === null ? null : num(3) * 1048576,
                    temp: num(4),
                    power: num(5),
                    clock: num(6)
                });
            }
        }
    }

    Process {
        id: procScan

        command: ["sh", "-c", "cat /proc/[0-9]*/stat 2>/dev/null"]
        stdout: StdioCollector {
            onStreamFinished: root.parseProcesses(text)
        }
    }

    Process {
        id: df

        command: ["df", "-B1", "--output=source,target,fstype,size,used"]
        environment: ({ LC_ALL: "C" })
        stdout: StdioCollector {
            onStreamFinished: {
                const rows = text.split("\n").slice(1).map(line => line.trim().match(/^(\/dev\/\S+)\s+(.+?)\s+(\S+)\s+(\d+)\s+(\d+)$/)).filter(m => m && Number(m[4]) > 1e8);
                const seen = new Set();
                // Btrfs subvolumes share one pool: keep the first mount point of each device.
                root.mounts = rows.filter(m => !seen.has(m[1]) && seen.add(m[1])).map(m => ({
                    source: m[1],
                    target: m[2],
                    type: m[3],
                    size: Number(m[4]),
                    used: Number(m[5])
                }));
            }
        }
    }

    Process {
        id: probe

        command: ["sh", Quickshell.shellPath("scripts/probe-hardware.sh")]
        stdout: StdioCollector {
            onStreamFinished: {
                root.parseProbe(text);
                root.refresh(null);
            }
        }
    }
}
