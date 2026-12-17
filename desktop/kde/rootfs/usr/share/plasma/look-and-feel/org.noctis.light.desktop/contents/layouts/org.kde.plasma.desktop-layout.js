// First start of the Plasma session: a slim bar with a centred clock and a floating dock.
var bar = new Panel
bar.location = "top"
bar.height = 2 * Math.ceil(gridUnit * 1.6 / 2)
bar.floating = false

bar.addWidget("org.kde.plasma.kickoff")
bar.addWidget("org.kde.plasma.pager")
bar.addWidget("org.kde.plasma.panelspacer")
var clock = bar.addWidget("org.kde.plasma.digitalclock")
clock.currentConfigGroup = ["Appearance"]
clock.writeConfig("dateDisplayFormat", "BesideTime")
bar.addWidget("org.kde.plasma.panelspacer")
bar.addWidget("org.kde.plasma.systemtray")

var dock = new Panel
dock.location = "bottom"
dock.height = 2 * Math.ceil(gridUnit * 2.8 / 2)
dock.floating = true
dock.alignment = "center"
dock.lengthMode = "fit"
dock.hiding = "dodgewindows"
var tasks = dock.addWidget("org.kde.plasma.icontasks")
tasks.currentConfigGroup = ["General"]
tasks.writeConfig("launchers", [
    "preferred://filemanager",
    "preferred://browser",
    "applications:kitty.desktop",
    "applications:systemsettings.desktop"
])

var screens = desktopsForActivity(currentActivity())
for (var i = 0; i < screens.length; i++) {
    screens[i].wallpaperPlugin = "org.kde.image"
}
