// The application menu carries the Noctis mark instead of the KDE logo.
if (applet.readConfig("icon", "start-here-kde") == "start-here-kde") {
    applet.currentConfigGroup = ["General"]
    applet.writeConfig("icon", "/usr/share/noctis/branding/icons/noctis-symbolic.svg")
}
