.pragma library

// Navigation of the settings window. `find` lists the settings of a page so that the search
// field can lead to them.
const PAGES = [
    { id: "profiles", file: "Profiles", group: "Personnalisation", title: "Profils", icon: "layers", find: ["Apparence", "Thème complet", "Dupliquer un profil", "Renommer un profil", "Importer un profil", "Exporter un profil", "Revenir en arrière"] },
    { id: "wallpaper", file: "WallpaperPage", group: "Personnalisation", title: "Fond d'écran", icon: "image", find: ["Image de fond", "Fond animé", "Vidéo", "Mettre en pause le fond animé", "Images par seconde", "Diaporama"] },
    { id: "colors", file: "ColorsPage", group: "Personnalisation", title: "Couleurs", icon: "palette", find: ["Mode sombre", "Mode clair", "Couleur d'accent", "Couleurs du fond d'écran", "Palette"] },
    { id: "layout", file: "LayoutPage", group: "Personnalisation", title: "Espaces et dispositions", icon: "layout", find: ["Fibonacci", "Maître", "Défilement", "Monocle", "Fenêtres flottantes", "Espaces de travail"] },
    { id: "display", file: "DisplayPage", group: "Système", title: "Écran", icon: "display", find: ["Luminosité", "Résolution", "Fréquence de rafraîchissement", "Échelle"] },
    { id: "audio", file: "AudioPage", group: "Système", title: "Son", icon: "volume", find: ["Volume", "Sortie audio", "Microphone", "Casque", "Volume au-delà de 100 %"] },
    { id: "network", file: "NetworkPage", group: "Système", title: "Réseau", icon: "wifi", find: ["Wi-Fi", "Ethernet", "Filaire", "Mode hors ligne"] },
    { id: "bluetooth", file: "BluetoothPage", group: "Système", title: "Bluetooth", icon: "bluetooth", find: ["Appareils", "Écouteurs", "Souris", "Associer un appareil"] },
    { id: "notifications", file: "NotificationsPage", group: "Système", title: "Notifications", icon: "bell", find: ["Ne pas déranger", "Durée d'affichage", "Position des notifications", "Historique"] },
    { id: "performance", file: "PerformancePage", group: "Système", title: "Performances", icon: "gauge", find: ["Profil d'alimentation", "Processeur", "Mémoire", "Fréquence des moniteurs"] },
    { id: "power", file: "PowerPage", group: "Système", title: "Énergie", icon: "bolt", find: ["Batterie", "Veille", "Autonomie", "Éteindre", "Redémarrer"] },
    { id: "security", file: "SecurityPage", group: "Système", title: "Sécurité", icon: "shield", find: ["Niveau de sécurité", "Couper les communications", "SELinux", "Pare-feu", "Diagnostic", "Connexions actives"] },
    { id: "vpn", file: "VpnPage", group: "Système", title: "VPN", icon: "key", find: ["WireGuard", "OpenVPN", "Importer un VPN", "Coupure si le VPN tombe"] },
    { id: "apps", file: "AppsPage", group: "Système", title: "Applications", icon: "apps", find: ["Modules", "Catalogue", "Installer", "Navigateur par défaut"] },
    { id: "updates", file: "UpdatesPage", group: "Système", title: "Mises à jour", icon: "download", find: ["Correctifs de sécurité", "Paquets", "Redémarrage requis"] },

    { id: "animations", file: "AnimationsPage", group: "Avancé", title: "Animations", icon: "motion", find: ["Vitesse des animations", "Désactiver les animations"] },
    { id: "blur", file: "BlurPage", group: "Avancé", title: "Transparence et flou", icon: "blur", find: ["Opacité", "Taille du flou", "Passes de flou", "Vibrance", "Contraste", "Grain", "Opacité des panneaux"] },
    { id: "borders", file: "BordersPage", group: "Avancé", title: "Bordures et espaces", icon: "border", find: ["Espace entre les fenêtres", "Marges", "Arrondi", "Épaisseur des bordures", "Ombres"] },
    { id: "fonts", file: "FontsPage", group: "Avancé", title: "Polices et icônes", icon: "type", find: ["Police de l'interface", "Police à chasse fixe", "Thème d'icônes"] },
    { id: "bar", file: "BarPage", group: "Avancé", title: "Barre", icon: "bar", find: ["Style de la barre", "Masquage automatique de la barre", "Secondes", "Titre de la fenêtre"] },
    { id: "dock", file: "DockPage", group: "Avancé", title: "Dock", icon: "dock", find: ["Taille du dock", "Masquage automatique du dock", "Favoris", "Agrandissement au survol"] },
    { id: "widgets", file: "WidgetsPage", group: "Avancé", title: "Widgets", icon: "widgets", find: ["Widgets du bureau", "Horloge", "Moniteurs système", "Météo"] },
    { id: "binds", file: "BindsPage", group: "Avancé", title: "Raccourcis", icon: "keyboard", find: ["Clavier", "Touches"] },
    { id: "rules", file: "RulesPage", group: "Avancé", title: "Règles de fenêtres", icon: "window", find: ["user.lua", "Réglages personnels de Hyprland"] },
    { id: "levels", file: "LevelsPage", group: "Avancé", title: "Profils de sécurité", icon: "shield-lock", find: ["Quotidien", "Réseau sécurisé", "Verrouillage", "Détail des protections"] },
    { id: "services", file: "ServicesPage", group: "Avancé", title: "Services système", icon: "activity", find: ["systemd", "Services en échec"] },
    { id: "transfer", file: "TransferPage", group: "Avancé", title: "Importer et exporter", icon: "upload", find: ["Fichier .noctisprofile", "Sauvegarde externe", "Réinitialiser la configuration"] },
    { id: "backup", file: "BackupPage", group: "Avancé", title: "Sauvegardes", icon: "history", find: ["Sauvegarde et restauration", "Instantanés", "Snapshots", "Points de restauration"] },
    { id: "boot", file: "BootPage", group: "Avancé", title: "Démarrage", icon: "boot", find: ["GRUB", "Délai du menu", "Système par défaut", "Animation de démarrage"] },
    { id: "identity", file: "IdentityPage", group: "Avancé", title: "Identité", icon: "user", find: ["Nom du système", "Logo", "Photo de profil", "Avatar"] }
];

function page(id) {
    return PAGES.find(p => p.id === id) || PAGES[0];
}

function plain(text) {
    return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// Pages whose title or one of whose settings contains every word of the query.
function search(query) {
    const words = plain(query).split(/\s+/).filter(w => w);
    const hits = text => words.every(w => plain(text).includes(w));
    return PAGES.map(p => {
        const inTitle = hits(p.title);
        const setting = p.find.find(hits) || "";
        return { page: p, inTitle: inTitle, setting: inTitle ? "" : setting };
    }).filter(r => r.inTitle || r.setting).sort((a, b) => Number(b.inTitle) - Number(a.inTitle));
}
