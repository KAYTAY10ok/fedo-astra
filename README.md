# Noctis

Une Fedora 45 personnelle : Hyprland en session principale, KDE Plasma en secours, une interface noir et blanc, et une
sécurité réglable par niveaux. Ce n'est pas une nouvelle distribution : les paquets et les mises à jour restent ceux
de Fedora.

| Pour… | Lis |
| --- | --- |
| Installer | [docs/INSTALLATION.md](docs/INSTALLATION.md) |
| Garder Windows à côté | [docs/DOUBLE-DEMARRAGE.md](docs/DOUBLE-DEMARRAGE.md) |
| Mettre à jour sans réinstaller | [docs/MISES-A-JOUR.md](docs/MISES-A-JOUR.md) |
| Alléger un ordinateur de 4 Go (édition Lite) | [docs/EDITIONS.md](docs/EDITIONS.md) |
| Réparer | [docs/RECUPERATION.md](docs/RECUPERATION.md) |
| Comprendre les niveaux de sécurité | [security/profils.md](security/profils.md) |
| Retirer | [docs/DESINSTALLATION.md](docs/DESINSTALLATION.md) |
| Savoir d'où vient chaque chose | [docs/PROVENANCE.md](docs/PROVENANCE.md) |
| Voir ce qui a été testé | [docs/RAPPORT-TESTS.md](docs/RAPPORT-TESTS.md) |

## Premiers raccourcis

`SUPER+Entrée` terminal · `SUPER+D` applications · `SUPER+C` réglages · `SUPER+G` fenêtre flottante ou en mosaïque ·
`SUPER+F1` à `F7` profils graphiques · `SUPER+S` sécurité · `SUPER+SHIFT+Échap` coupure du réseau · `SUPER+L` verrouiller

## Dossiers

| Dossier | Contenu |
| --- | --- |
| `installer/`, `kickstart/` | Assistant d'installation, vérification des signatures, configuration finale |
| `cli/` | Commande `noctis` (Python, bibliothèque standard seulement) |
| `helper/` | Partie administrateur, appelée à travers polkit |
| `desktop/` | Hyprland, interface Quickshell, thèmes, KDE, fichiers du compte |
| `profiles/` | Profils graphiques et niveaux de sécurité |
| `modules/` | Catalogue des logiciels optionnels |
| `editions/` | Éditions : réglages posés sur la même base |
| `boot/`, `login/` | Menu GRUB, animations Plymouth, écran de connexion |
| `system/` | Réglages système et confidentialité |
| `branding/`, `wallpapers/` | Logo, icônes et fonds d'écran originaux, avec leurs générateurs |
| `packages/` | Listes de paquets |
| `build/` | Fabrication du dépôt hors ligne et des images |
| `packaging/` | Paquet RPM, mise à jour d'un ordinateur installé, dépôt signé |
| `tests/` | Tests automatiques et pilotage des machines virtuelles |

## Construire l'image

Sur une Fedora 45, en administrateur :

```
bash build/fetch-base-iso.sh                         # image officielle, signature vérifiée
bash build/build_offline_repo.sh /var/tmp/noctis/repo # édition complète seulement, environ 4 Go
bash build/build_iso.sh --repo /var/tmp/noctis/repo noctis-complete.iso
bash build/build_iso.sh noctis-reseau.iso
```

Code : GPL-3.0-or-later. Illustrations : CC-BY-SA-4.0. Noctis est un remix indépendant, sans lien avec le projet Fedora.
