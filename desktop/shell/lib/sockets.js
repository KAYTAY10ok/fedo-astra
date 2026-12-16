.pragma library

// Parses `ss -tunpH`. The process column is only present for the user's own sockets.
function parse(text) {
    const rows = [];
    for (const line of text.split("\n")) {
        const f = line.trim().split(/\s+/);
        if (f.length < 6)
            continue;
        const local = split(f[4]);
        const peer = split(f[5]);
        if (isLoopback(peer.host) || peer.host === "*")
            continue;
        const process = line.match(/users:\(\("([^"]*)",pid=(\d+)/);
        rows.push({
            protocol: f[0],
            state: f[1],
            localPort: local.port,
            host: peer.host,
            port: peer.port,
            process: process ? process[1] : "",
            pid: process ? Number(process[2]) : 0
        });
    }
    return rows;
}

function split(address) {
    const at = address.lastIndexOf(":");
    return {
        host: address.slice(0, at).replace(/^\[|\]$/g, "").replace(/%.*$/, "").replace(/^::ffff:/, ""),
        port: address.slice(at + 1)
    };
}

function isLoopback(host) {
    return host === "::1" || host.startsWith("127.");
}

// Groups identical process/peer pairs so that a browser does not fill the list.
function group(rows) {
    const map = new Map();
    for (const row of rows) {
        const key = [row.process, row.host, row.port, row.protocol].join("|");
        const entry = map.get(key);
        if (entry)
            entry.count++;
        else
            map.set(key, Object.assign({ count: 1 }, row));
    }
    return [...map.values()].sort((a, b) => (a.process || "~").localeCompare(b.process || "~") || a.host.localeCompare(b.host));
}
