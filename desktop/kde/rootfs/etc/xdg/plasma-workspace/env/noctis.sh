# Read by startplasma before the session: takes the colours of the Hyprland profile out of the GTK
# files that both sessions share. Nothing may be printed here, and nothing may delay the login for long.
XDG_CURRENT_DESKTOP=KDE timeout 10 noctis session prepare >/dev/null 2>&1 </dev/null || true
