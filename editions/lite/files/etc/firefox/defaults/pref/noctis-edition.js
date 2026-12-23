// Noctis Lite: fewer Firefox processes kept in memory. These are defaults, about:config can change
// them. Each site still runs in its own process: the isolation between sites is not reduced.
// Pages of the same site and local pages share at most 4 processes. Default: 8
pref("dom.ipc.processCount", 4);
// One process started in advance for the next site instead of three.
pref("dom.ipc.processPrelaunch.fission.number", 1);
// Complete pages kept for the "back" button. Default: up to 8, depending on the memory
pref("browser.sessionhistory.max_total_viewers", 2);
