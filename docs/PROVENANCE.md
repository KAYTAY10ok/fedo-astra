# Provenance et licences

## Dans le système installé par défaut

| Source | Contenu | Vérification |
| --- | --- | --- |
| Fedora 45, dépôts `fedora` et `updates` | Presque tous les paquets | Clé `4F50 A611 4CD5 C697 6A7F 1179 655A 4B02 F577 861E`, identique dans le paquet `fedora-gpg-keys` et sur fedoraproject.org |
| COPR `sdegler/hyprland` | Hyprland, hyprlock, hypridle, hyprpicker, portail, uwsm, satty, mpvpaper, swww | Clé `64BB BF01 3D1C A5E4 BE5B 0552 C043 1042 0786 2204` ; `includepkgs` empêche tout autre paquet |
| Ce dépôt | Configurations, interface, outils, illustrations | Code original GPL-3.0-or-later, illustrations CC-BY-SA-4.0 |

Pourquoi un COPR : Hyprland a été retiré des dépôts officiels de Fedora (releng #12969). Un COPR est un dépôt
communautaire, donc un niveau de confiance inférieur à celui de Fedora ; c'est la raison du filtre `includepkgs`.

`swww` est archivé par son auteur depuis octobre 2025 ; son successeur s'appelle `awww` et n'est pas encore empaqueté
dans ce dépôt. Noctis utilise `awww` dès qu'il est présent.

Les modules optionnels ont chacun leur source, leur empreinte et leur risque dans `modules/*.json`. Rien n'est ajouté
sans demande.

## Projets étudiés

Aucun code ni aucune image de ces projets n'est copié. Ils ont servi de référence visuelle ou technique ; licences
relevées sur GitHub le 16 décembre 2026.

| Projet | Licence | Ce qui a été retenu |
| --- | --- | --- |
| [ilyamiro/serpantinum](https://github.com/ilyamiro/serpantinum) | AGPL-3.0 | Idée du carrousel de fonds inclinés et du tableau de bord (vidéos @ilyamiro.dev) |
| [caelestia-dots/shell](https://github.com/caelestia-dots/shell) | GPL-3.0 | Idée de l'interface continue sous Quickshell |
| [snowarch/iNiR](https://github.com/snowarch/iNiR), [Elvislrd/inir-niri](https://github.com/Elvislrd/inir-niri) | GPL-3.0 | Idée des widgets de bureau |
| [end-4/dots-hyprland](https://github.com/end-4/dots-hyprland) | GPL-3.0 | Comparaison d'architecture |
| [mylinuxforwork/dotfiles](https://github.com/mylinuxforwork/dotfiles) (ML4W) | GPL-3.0 | Comparaison : profils et réglages graphiques |
| [JaKooLit/Fedora-Hyprland](https://github.com/JaKooLit/Fedora-Hyprland) | GPL-3.0 | Comparaison : liste de paquets Fedora |
| Waybar | MIT | Écarté : Quickshell couvre barre, dock et widgets avec une seule technologie |
| [evilsocket/opensnitch](https://github.com/evilsocket/opensnitch) | GPL-3.0 | Module optionnel |
| [Almamu/linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine) | GPL-3.0 | Documenté, non inclus |

Les dépôts d'origine de @raxxus.dev, @shortech et @archpitafio n'ont pas été trouvés. Les « 43pr » visibles
publiquement sont des dérivés sous licence MIT.
