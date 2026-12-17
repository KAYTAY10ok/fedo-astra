.pragma library

// Steps of the first-start assistant, in order. Every one of them can be skipped.
const STEPS = [
    { id: "hello", file: "HelloStep", name: "Bienvenue", icon: "noctis" },
    { id: "identity", file: "IdentityStep", name: "Identité", icon: "user", title: "Vous et ce système", detail: "Votre photo apparaît à la connexion et au verrouillage. Aucun compte en ligne n'est nécessaire." },
    { id: "look", file: "LookStep", name: "Apparence", icon: "palette", title: "Choisissez une ambiance", detail: "Le profil s'applique aussitôt : disposition des fenêtres, effets, barre, dock, widgets et couleurs. Vous pourrez en changer à tout moment." },
    { id: "security", file: "SecurityStep", name: "Sécurité", icon: "shield", title: "Niveau de protection", detail: "SELinux et le pare-feu restent actifs à tous les niveaux. « Quotidien » convient à la plupart des usages." },
    { id: "network", file: "NetworkStep", name: "Réseau", icon: "wifi", title: "Connexion au réseau", detail: "Le système fonctionne sans Internet ; la connexion sert aux mises à jour et aux applications." },
    { id: "vpn", file: "VpnStep", name: "VPN", icon: "key", title: "Importer un VPN", detail: "Facultatif. Noctis ne fournit aucun VPN : utilisez le fichier remis par votre fournisseur ou votre entreprise." },
    { id: "browser", file: "BrowserStep", name: "Navigateur", icon: "globe", title: "Navigateur par défaut", detail: "Celui qui ouvre les liens. D'autres navigateurs sont proposés à l'étape suivante." },
    { id: "apps", file: "AppsStep", name: "Applications", icon: "apps", title: "Applications facultatives", detail: "Rien n'est coché d'avance. La source, la clé et les risques sont affichés avant chaque installation." },
    { id: "updates", file: "UpdatesStep", name: "Mises à jour", icon: "download", title: "Rester à jour", detail: "Les paquets viennent de Fedora et des sources que vous acceptez ; leurs signatures sont toujours vérifiées." },
    { id: "done", file: "DoneStep", name: "C'est prêt", icon: "check", title: "Tout est prêt", detail: "Chaque choix reste modifiable dans les Réglages." }
];
