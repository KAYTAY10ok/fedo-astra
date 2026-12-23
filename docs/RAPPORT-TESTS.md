# Rapport de tests

Ce rapport distingue trois niveaux, sans les mélanger :

* **Machine virtuelle** : QEMU/KVM 11.1 dans WSL 2 sous Windows 11, firmware OVMF (UEFI, avec et sans Secure Boot),
  carte graphique virtio sans accélération 3D (rendu logiciel llvmpipe), disque NVMe virtuel de 64 Gio, 8 processeurs
  virtuels et 5 à 6 Gio de mémoire. Hôte : Lenovo 20TJS0B100, Intel Xeon W-10855M, 32 Go.
* **Banc d'essai** : un composant lancé seul (compositeur sans écran, espaces de noms réseau, conteneur, faux
  programmes).
* **Matériel réel** : **aucun essai n'a été fait sur une machine physique.** La clé n'a pas encore démarré un ordinateur
  réel. Rien dans ce rapport ne vaut pour un GPU, un Wi-Fi, un Bluetooth, une batterie, un écran HiDPI ou un vrai
  Windows.

Les durées viennent d'une seule mesure, dans une machine virtuelle dont l'hôte faisait autre chose en même temps. Ce
sont des ordres de grandeur, pas des performances.

## 1. Installation complète en machine virtuelle

### Disque seul, chiffré, hors ligne (17 décembre 2026)

Image complète (5,4 Go), réseau débranché, UEFI sans Secure Boot. L'assistant a été piloté par un script qui lit l'écran
(OCR) et tape au clavier comme une personne, avec la disposition suisse romande.

| Étape | Résultat |
| --- | --- |
| Menu de la clé, assistant (12 écrans) | Affichés en français ; disposition suisse romande appliquée (vérifiée par la saisie de `zy-_/:`) |
| Phrase de passe trop courte | Refusée |
| Confirmation écrite `EFFACER nvme0n1` | Nécessaire pour lancer l'installation |
| Paquets | 1686 installés depuis la clé, en 15 à 20 minutes |
| Étapes de configuration Noctis | 11 sur 11 réussies (`/var/lib/noctis/install-report.json`) |
| Premier démarrage | Menu GRUB Noctis, demande de phrase de passe Plymouth, écran de connexion SDDM, bureau Hyprland |
| Durée du démarrage | 0,9 s noyau, 2,6 s d'espace utilisateur après le déverrouillage du disque |
| SELinux | Enforcing, politique targeted |
| Chiffrement | LUKS2, aes-xts-plain64, clé de 512 bits ; Btrfs pour `/` et `/home` |
| Paquets signés | 1686 sur 1686 par une clé approuvée ; 0 sans signature |
| Services en échec | 0 |
| Ports ouverts | Aucun port réseau à l'écoute, sauf les résolveurs locaux (127.0.0.53 et 127.0.0.54) et chrony sur 127.0.0.1 |
| Mot de passe et phrase de passe de test | Absents de `/root`, `/etc`, `/var/log`, `/boot` et `/var/lib/noctis` |
| Fichiers Noctis installés | 0 différence avec le manifeste (empreintes SHA-256) |
| Instantané « Installation de Noctis » | Présent (snapper, configurations root et home) |
| `noctis doctor` | 12 contrôles en ordre, 0 échec, 3 indéterminés : Secure Boot désactivé dans ce test, aucune recherche de mises à jour faite, Hyprland pas lancé dans la console de test |

Défauts trouvés par cet essai, puis corrigés :

* Hyprland signalait 3 options obsolètes.
* `noctis doctor` lisait mal la sortie de dnf traduite en français.
* Trois applets en double dans la barre.
* L'entrée « UEFI Firmware Settings » de Fedora en plus de la nôtre.
* La session Hyprland gérée par uwsm était proposée par défaut.
* Il manquait le fond de l'écran de connexion.

Un refus de démarrage de la clé (« Unsupported ») s'est produit une fois, au redémarrage qui suit l'installation. Il n'a
pas pu être reproduit : démarrage à froid, à chaud, puis avec la mémoire UEFI de la machine installée, tous normaux.

### À côté de Windows, Secure Boot actif (17 décembre 2026)

Le disque imite une installation de Windows 11 (`tests/vm/make_windows_disk.sh`) : partition EFI de 100 Mio avec
`EFI/Microsoft/Boot`, partition réservée, NTFS de 12 Gio, partition de récupération, 51 Gio libres. **Ce n'est pas un
vrai Windows** : la détection, la conservation des partitions et le menu sont testés, pas Windows lui-même.

| Contrôle | Résultat |
| --- | --- |
| Détection | « Contenu actuel : Windows », partition de récupération annoncée et conservée, 51,2 Gio utilisés |
| Secure Boot | L'installateur et le système installé démarrent avec Secure Boot actif (OVMF, clés Microsoft) |
| Partitions Windows, réservée, de récupération | Identiques au bit près (SHA-256 de chaque partition) |
| Entrées de la table GPT | Mêmes positions, types et identifiants ; seul le nom de la partition EFI change |
| `EFI/Microsoft` (chargeur et BCD) | Identique |
| `EFI/Boot/bootx64.efi` | Remplacé par le chargeur de Fedora, comme pour toute installation de Fedora |

### Après la relecture (18 décembre 2026)

Mêmes conditions, image reconstruite avec toutes les corrections :

* **UEFI, disque seul chiffré** : 16 étapes de configuration sur 16 réussies, installation en 8 min 34 s, 0 service
  en échec. Aucun refus SELinux causé par Noctis ; les deux refus relevés viennent de la console kmscon de Fedora et de
  l'outil de test. `noctis doctor` : 12 en ordre, 0 échec.
* **Ancien mode BIOS, disque seul chiffré** : installation en 11 min 29 s, 16 étapes sur 16, partition « BIOS boot » et
  LUKS2. Le menu GRUB s'affichait en 640×480 et le titre chevauchait la première entrée ; les résolutions sont
  maintenant demandées dans l'ordre 1920×1080, 1600×900, 1366×768, etc., et le menu s'affiche en 1920×1080.
* **Retour en arrière** : instantané pris, paquet `cmatrix` supprimé, puis instantané restauré. Après redémarrage, le
  paquet est revenu, le système démarre, 0 service en échec, et un instantané de sécurité a été pris avant la
  restauration. Défaut trouvé et corrigé : les instantanés créés par Noctis n'apparaissaient pas dans `snapper list`
  avant le redémarrage, car ils contournaient le service `snapperd`.
* **Session de secours KDE Plasma** : choisie à l'écran de connexion, elle s'ouvre avec le thème Noctis (couleurs,
  fond d'écran, barre). L'assistant de bienvenue de Plasma s'affiche aussi à la première ouverture.
* **Limite connue de Hyprland 0.57** : si la session est tuée de force (`loginctl terminate-user`), le lanceur
  `start-hyprland` s'arrête avec un vidage mémoire. Une extinction normale avec la session ouverte n'en produit pas.

## 2. Relecture contradictoire du code

Quatre relecteurs ont cherché des défauts avec un scénario d'échec concret : installateur, outils privilégiés,
session, interface. Chaque défaut a ensuite été vérifié par un second agent qui essayait de le réfuter. 53 défauts
confirmés ont été corrigés, chacun avec un test de non-régression lorsque c'était possible. Les plus importants :

* un disque chiffré ou formaté sans table de partitions était présenté comme « vide » ;
* une partition EFI presque pleine produisait une installation qui ne démarrait pas ;
* le chargeur d'un Fedora existant était remplacé sans avertissement ;
* une nouvelle tentative après une installation interrompue n'était pas proposée ;
* n'importe quel programme de la session pouvait ajouter un serveur VPN à la liste autorisée par le coupe-circuit ;
* une restauration d'instantané pouvait désactiver le coupe-circuit ;
* un nom de fichier de fond d'écran pouvait injecter de la configuration dans l'écran de verrouillage ;
* les notifications n'étaient jamais libérées.

## 3. Suites de tests automatiques (18 décembre 2026)

| Suite | Résultat |
| --- | --- |
| `tests/cli` (outil `noctis`) | 195 tests réussis |
| `tests/desktop` (configuration Hyprland, dispositions) | 23 réussis, 4 ignorés (Hyprland refuse de vérifier sa configuration en root) |
| `tests/security` (outils privilégiés, coupe-circuit dans des espaces de noms réseau, Btrfs, snapper, GRUB réels) | 88 réussis |
| `tests/installer` (assistant, génération du kickstart, configuration finale) | 37 réussis |
| `tests/installer/test_signatures.py` (paquets altérés, clé absente, clé non épinglée) | 4 sur 4 |
| `security/check_modules.py` (modules optionnels) | 52 modules valides |
| `tests/boot/check.sh` (thèmes GRUB, Plymouth, SDDM) | Tout passe |
| `tests/shell/smoke.sh` (toutes les surfaces de l'interface, sans avertissement QML) | Réussi |

## 4. Bancs d'essai

| Composant | Ce qui a été vérifié | Limite |
| --- | --- | --- |
| Profils graphiques | Changement de profil avec fenêtres ouvertes, retour automatique en cas d'erreur, dispositions en spirale, maître-pile, flottantes | Hyprland en rendu logiciel, un seul écran |
| Fond d'écran | Vidéo via mpvpaper, pause et reprise, image fixe en Ultra Performance | Pas de batterie ni de décodage matériel réel |
| Coupe-circuit VPN | Règles nftables dans des espaces de noms réseau avec WireGuard local, fuites DNS et IPv6 | Aucun serveur VPN réel |
| Coupure d'urgence | Coupure et rétablissement local, y compris depuis une console texte | Radios Wi-Fi et Bluetooth simulées |
| Machines jetables (Verrouillage) | Mode léger bubblewrap ; mode machine virtuelle avec une image de remplacement | L'image Fedora Cloud officielle n'a pas été téléchargée |
| Menu GRUB | Captures à 1024×768, 1920×1080 et 3840×2160 | 1366×768 et 2560×1440 non capturés |
| Plymouth | Deux thèmes, demande de phrase de passe, verrouillage des majuscules | Vu en machine virtuelle seulement |

## 5. Ce qui n'a pas encore été testé

* Démarrage et installation sur un ordinateur réel. Pilotes graphiques, NVIDIA en particulier.
* Wi-Fi, Bluetooth, batterie, rétroéclairage, capteurs de température, plusieurs écrans.
* Un vrai Windows avec BitLocker ou le démarrage rapide.
* L'installation par Internet de bout en bout.
* Une mise à jour réelle du système installé depuis Internet.
* Des captures de trafic réseau prolongées après l'installation : l'inventaire de confidentialité
  ([../security/confidentialite.md](../security/confidentialite.md)) se fonde sur la configuration des paquets.

## 6. Reproduire

Les scénarios en machine virtuelle sont dans `tests/vm/` :

* `install.sh` pilote l'assistant ;
* `firstboot.sh` démarre le système installé et collecte les faits avec `guest/check.sh` ;
* `make_windows_disk.sh` crée le disque Windows simulé et vérifie ses partitions.

Ils s'exécutent en root sur une machine Fedora avec QEMU, OVMF et tesseract.

## 7. Image livrée

Première version, remplacée par celle de la section 10. `noctis-45.iso`, construite le 18 décembre 2026 depuis le commit `2e32d62` :

* taille : 5 483 134 976 octets ;
* SHA-256 : `3c0a028c7b4cefcf0fb9ce3a68d81d418fcf46782801b7e82a719fec626cd9bc` ;
* le contrôle d'intégrité intégré (`checkisomd5`) réussit ;
* elle contient deux images de démarrage El Torito (BIOS et UEFI), une table MBR protectrice et une table GPT ;
* elle affiche son menu en machine virtuelle, démarrée comme une clé USB en UEFI, en UEFI avec Secure Boot et en BIOS.

## 8. Clé Ventoy : ne fonctionne pas

Essayé le 18 décembre 2026 en machine virtuelle, avec les fichiers et le secteur de démarrage d'une vraie clé
Ventoy 1.1.12. Ventoy affiche l'image et son menu, en UEFI et en BIOS, puis l'installateur attend sans fin un disque
qu'il ne trouve pas. Ventoy dépose ses scripts dans `/lib/dracut/hooks`, alors que dracut 111 (Fedora 45) les lit dans
`/var/lib/dracut/hooks`. Un lien entre les deux dossiers n'a pas suffi. Avec Secure Boot, Ventoy affiche en plus
« Security Violation » tant que sa propre clé n'est pas enregistrée.

L'image doit donc être écrite directement sur une clé qui lui est réservée, ce qui est le chemin testé plus haut.

## 9. Ordinateur à 4 Go de mémoire (18 décembre 2026)

Machine virtuelle de 3840 Mio (3641 Mio visibles par le système) et 2 cœurs, sans carte graphique. Image de la
section 7, disque seul chiffré, sans Internet. L'installation réussit en 12 min 22 s.

Mémoire et processeur mesurés pendant 30 s par `tests/vm/guest/measure.sh`, dans une même session, profil après profil.
Les terminaux ouverts par le premier profil restent donc comptés en partie dans les suivants.

| État | Mémoire utilisée | Disponible | Échange | Processeur |
|---|---|---|---|---|
| Cinematic Cyberpunk | 1366 Mio, 1614 au second passage | 2274, 2027 | 0 | 97 % |
| Cyberpunk monochrome | 1404 Mio | 2237 | 0 | 29 % |
| Cinématique libre | 1771 Mio | 1869 | 0 | 98 % |
| Développement | 1585 Mio | 2055 | 0 | 97 % |
| Minimaliste sombre | 1582 Mio | 2058 | 0 | 97 % |
| Minimaliste clair | 1581 Mio | 2059 | 0 | 96 % |
| Ultra Performance | 1553 Mio | 2087 | 0 | 0,3 % |
| Ultra Performance et Firefox | 2075 Mio | 1565 | 0 | 1,1 % |
| Idem, une dizaine d'onglets | 2211 Mio | 1430 | 0 | 1,0 % |

Les onglets affichaient des pages internes de Firefox : de vrais sites demandent nettement plus.

**Le processeur élevé vient du flou calculé sans carte graphique.** Au repos, le bureau ne redessine que quelques fois
par seconde (curseur, horloge), mais chaque image floutée coûte environ 0,3 s de calcul à cette machine. Sans flou,
Hyprland retombe à 0 %. Un vrai circuit graphique fait ce travail, mais son coût n'a pas été mesuré. Une première
explication, une boucle de redessin dans Hyprland, a été écartée par la trace des messages Wayland.

En conséquence, sous 6 Gio de mémoire, l'assistant présélectionne « Ultra Performance » (sans flou) et aucun groupe de
logiciels.

## 10. Image actuelle, installée à côté de Windows avec 4 Go (18 décembre 2026)

`noctis-45-v2.iso`, construite depuis le commit `cd14891` : 5 483 134 976 octets, SHA-256
`2554469ed9c062864ceea8e8d0ac4983748e1d91b1193ad720323421064631ce`. `checkisomd5` réussit et le menu s'affiche en UEFI,
en UEFI avec Secure Boot et en BIOS.

Installation dans l'espace libre du disque Windows **simulé**, machine virtuelle de 3840 Mio et 2 cœurs, Secure Boot
actif, sans Internet, choix présélectionnés par l'assistant :

* installation en 11 min 52 s, puis premier démarrage réussi ;
* partitions de Windows et fichiers `EFI/Microsoft` inchangés, entrée « Windows Boot Manager » présente dans le menu ;
* profil « Ultra Performance » actif, aucun groupe de logiciels, 1112 Mio de mémoire utilisés à l'ouverture du bureau ;
* 0 service en échec, 1688 paquets dont aucun sans signature, SELinux actif, `noctis doctor` : 13 en ordre, 0 échec.

Non testé : démarrer un vrai Windows depuis ce menu, et tout ordinateur réel.

### Clé écrite

Le 18 décembre 2026, l'image de cette section a été écrite sur une clé de 8 Go (8 053 063 680 octets), puis relue en
entier depuis la clé : même SHA-256 que l'image, signature MBR et en-tête GPT présents. La clé n'a pas encore démarré
un ordinateur réel.

## 11. Corrections d'affichage (20 décembre 2026)

Six bugs vus sur le portable de test (photos de l'utilisateur), corrigés puis vérifiés **dans une session sway sans
écran** (WSL, Quickshell 0.2.1, kitty 0.49.2), pas sous Hyprland ni sur le portable.

| Bug | Vérification | Résultat |
| --- | --- | --- |
| Cartes de « Espaces et dispositions » qui débordent | Captures en 1920×1080, 1366×768 et 940×700 | Rien ne déborde ; une colonne quand la fenêtre est étroite |
| Terminal sans focus visible | Test du contraste des couleurs (mono, 7 accents) ; capture kitty | Curseur bloc blanc visible ; bordure de 2 px et atténuation non vérifiables sous sway |
| Tuiles horloge, cmatrix, cava coupées | Tests automatiques ; capture de la tuile horloge à 200×130 | Horloge entière, police réduite |
| Widgets qui se superposent | Tests de grille sur 7 profils et 5 résolutions ; captures avec les widgets du profil libre | Aucun chevauchement, même en 940×700 |
| Dock qui clignote | 6 captures à 80 ms d'intervalle, pointeur immobile, à 4 positions | Images identiques ; l'icône agrandie reste dans le dock |
| fastfetch qui se coupe, lignes repliées | Captures à 1100×700, 640×420, 420×300 | La police du terminal se réduit (6,5 pt au minimum) ; aucune ligne repliée |

Le test de toutes les surfaces du shell passe en profils cinématique et mono, en 1920×1080 et 1366×768, sans
avertissement QML. Reste à vérifier sur le portable : bordure et atténuation sous Hyprland, rendu réel des polices.

## 12. Mise à jour sans réinstallation (23 décembre 2026)

Conteneurs Fedora 45 avec les vrais `rpm`, `dnf5`, `dracut` et Plymouth. **Ni le portable, ni une machine virtuelle
complète** : pas de SELinux actif, pas de Btrfs, pas de session graphique, pas de démarrage réel.

| Vérification | Résultat |
| --- | --- |
| `tests/packaging/migration.sh` : fichiers de la première image (commit `0fde8bc`), puis paquet construit sur place | Les corrections d'affichage arrivent ; réglages modifiés, fichiers personnels et niveau de sécurité conservés ; archive relue |
| Même scénario : version suivante par `dnf upgrade` depuis un dépôt signé avec une clé d'essai | Installée, signature vérifiée |
| Même scénario : paquet signé par une autre clé | Refusé par DNF |
| Même scénario : `dnf remove noctis` | Fichiers retirés, compte intact |
| Thème de démarrage modifié, noyau 7.3.10, nom personnalisé | Image de démarrage reconstruite et relue avec `lsinitrd` ; le nom personnalisé est conservé |
| `tests/packaging/test_packaging.py` | Liste des fichiers, étapes d'après mise à jour, échec d'une étape sans blocage des autres |

Entre la première image et cette version, aucun fichier de démarrage n'a changé : la première mise à jour du portable ne touche
ni GRUB ni l'image de démarrage. La régénération du menu GRUB n'est testée qu'avec un GRUB simulé. Reste à vérifier : le portable,
les étiquettes SELinux après la mise à jour, la publication sur GitHub Pages.

## 13. Édition Lite (23 décembre 2026)

Machine virtuelle de 3840 Mio (3644 Mio visibles) et 4 cœurs, entièrement émulée, sans carte graphique : 1689 paquets de
Fedora 45 et de Noctis, SELinux actif, session Hyprland ouverte automatiquement, sans Internet. Mesures au repos, écran de
bienvenue fermé. « Mémoire des programmes » est la mémoire anonyme du noyau (`AnonPages`), plus stable que la mémoire
« utilisée », qui varie de 80 Mio d'un démarrage à l'autre avec les tampons d'affichage.

| Mesure | Standard | Lite |
| --- | --- | --- |
| Mémoire des programmes, profil « Ultra Performance » | 331 Mio | 293 Mio |
| Service des modes d'alimentation | 43 Mio (`tuned`, `tuned-ppd`) | 1,2 Mio (`power-profiles-daemon`) |
| Firefox avec 8 pages locales : mémoire ajoutée | 1270 Mio | 1149 Mio |
| Même mémoire rangée dans zram | 264 Mio dans 63 Mio (`lzo-rle`) | 260 Mio dans 41 Mio (`zstd`) |

Chaque valeur vient d'un seul passage. Mémoire « utilisée » : 724 Mio en Standard avec « Ultra Performance ». Les 1,4 à
1,8 Gio de la section 9 comptaient aussi les terminaux du premier profil et les profils essayés ensuite.

| Vérification | Résultat |
| --- | --- |
| Standard → Lite → Standard → Lite avec de vrais paquets (`dnf swap`, signatures vérifiées) | Services et fichiers corrects à chaque étape |
| Même commande sans Internet | L'ancien service reste actif, un avertissement l'explique |
| Refus SELinux pendant la session Lite | aucun |
| Réglages → Performances, à la souris : « Revenir à Standard », mot de passe, sans Internet | Édition changée, les modes d'alimentation répondent toujours, Lite conseillée |
| Dépôt hors ligne de l'image, reconstruit en entier | 2569 paquets signés, Standard et Lite installables sans Internet |

Deux erreurs corrigées grâce à ces mesures : `zram-generator` ignore les liens symboliques, donc `zstd` n'était pas appliqué ;
un réglage qui gardait environ 90 Mio toujours libres a été retiré.

Non testé : le portable, l'installation complète depuis une clé avec le choix Lite, l'effet sur la batterie.
