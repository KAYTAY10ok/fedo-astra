.pragma library

// French names of the keys of a shortcut, from one entry of "hyprctl binds -j".
const NAMES = {
    "Return": "Entrée", "Space": "Espace", "Escape": "Échap", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓", "Backspace": "Retour arrière",
    "Delete": "Suppr", "Print": "Impr. écran", "Prior": "Page préc.", "Next": "Page suiv.", "Tab": "Tab", "mouse:272": "Clic gauche", "mouse:273": "Clic droit",
    "mouse:274": "Clic central", "mouse_up": "Molette haut", "mouse_down": "Molette bas",
    "XF86AudioRaiseVolume": "Volume +", "XF86AudioLowerVolume": "Volume −", "XF86AudioMute": "Muet", "XF86AudioMicMute": "Micro", "XF86AudioPlay": "Lecture",
    "XF86AudioPause": "Pause", "XF86AudioNext": "Suivant", "XF86AudioPrev": "Précédent", "XF86MonBrightnessUp": "Luminosité +", "XF86MonBrightnessDown": "Luminosité −",
    "XF86PowerOff": "Bouton d'alimentation"
};
const MODIFIERS = [[64, "Super"], [4, "Ctrl"], [8, "Alt"], [1, "Maj"]];

function of(bind) {
    const key = bind.key || (bind.keycode ? "code " + bind.keycode : "");
    const name = NAMES[key] || NAMES[key.charAt(0).toUpperCase() + key.slice(1).toLowerCase()] || (key.length === 1 ? key.toUpperCase() : key);
    return [...MODIFIERS.filter(m => bind.modmask & m[0]).map(m => m[1]), name].filter(k => k);
}
