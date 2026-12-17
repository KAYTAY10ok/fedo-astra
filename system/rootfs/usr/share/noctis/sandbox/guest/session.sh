# Sourced by the login shell of the user "sandbox" in the virtual machine (bash).
if [[ $(tty) == /dev/tty1 ]]; then
    # Keyboard and language of the host. The file comes from the same disc as the untrusted ones:
    # only these names and these characters are accepted.
    if [[ -r /fichiers/.noctis-sandbox ]]; then
        while IFS='=' read -r name value; do
            if [[ $name =~ ^(LANG|XKB_DEFAULT_(LAYOUT|VARIANT|MODEL|OPTIONS))$ && $value =~ ^[A-Za-z0-9_.,:@\(\)-]+$ ]]; then
                export "$name=$value"
            fi
        done </fichiers/.noctis-sandbox
    fi
    # There is no graphics acceleration: draw with the processor.
    export WLR_RENDERER=pixman LIBGL_ALWAYS_SOFTWARE=1 XDG_CURRENT_DESKTOP=labwc XDG_SESSION_TYPE=wayland
    labwc -s 'thunar /fichiers' 2>/dev/null
    exit
fi
