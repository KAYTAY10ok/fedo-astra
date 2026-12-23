# Installer Noctis

Noctis est une Fedora 45 classique (DNF, systemd, SELinux) avec une session Hyprland complète et KDE Plasma en
secours. La clé part de l'image réseau officielle de Fedora, vérifiée par signature avant modification.

## Les deux éditions

| Édition | Taille | Internet pendant l'installation |
| --- | --- | --- |
| Réseau | environ 1,3 Go | Obligatoire (2 à 5 Gio téléchargés) |
| Complète | environ 5,5 Go | Inutile : tous les paquets sont sur la clé |

Les deux se lancent de la même façon. L'assistant dit laquelle tu utilises et refuse de continuer sans source valide.

## Avant de commencer

1. Sauvegarde tes données sur un autre support. Aucune installation n'est sans risque.
2. Branche l'ordinateur au secteur.
   Ne passe pas par Ventoy : la version 1.1.12 ne démarre pas l'installateur de Fedora 45 (voir RAPPORT-TESTS.md).
3. Démarre sur la clé : touche F12, F9, F8 ou Échap selon la marque, puis l'entrée **UEFI** de la clé.
4. Choisis « Installer Noctis ». « Vérifier la clé » échoue à tort dès que Windows a vu la clé : il déplace la copie de
   secours de la table des partitions, sans toucher au reste. Pour contrôler la clé, compare-la à l'image.

Avec 4 Go de mémoire, l'assistant conseille l'édition Lite ([EDITIONS.md](EDITIONS.md)), « Ultra Performance » et aucun groupe de
logiciels. Tout reste modifiable.

Le démarrage sécurisé (Secure Boot) peut rester activé : le chargeur et le noyau sont ceux de Fedora, signés.

## Ce que demande l'assistant

Langue, clavier (avec essai), mode d'installation, source des logiciels, disque, chiffrement, compte, fuseau horaire,
édition, apparence, profil de sécurité, type de démarrage, groupes de logiciels, puis un récapitulatif.

**Rien n'est écrit sur un disque avant la dernière étape.** Il faut y taper une phrase qui contient le nom du disque :

* `EFFACER nvme0n1` efface tout le disque choisi ;
* `INSTALLER nvme0n1` n'utilise que l'espace libre (voir [DOUBLE-DEMARRAGE.md](DOUBLE-DEMARRAGE.md)).

Lis la ligne « Contenu actuel » : elle indique aussi les disques chiffrés ou formatés sans partition, et le chargeur de
démarrage d'un système installé sur un autre disque. « vide » veut dire qu'aucun format connu n'a été reconnu : un
volume VeraCrypt, par exemple, ne se distingue pas d'un disque vierge.

La clé d'installation n'apparaît jamais dans la liste des disques. Juste avant de commencer, l'assistant vérifie que
le disque confirmé est toujours le même (modèle, numéro de série, taille, contenu).

Le mode expert ouvre l'installateur Fedora complet, pour un partitionnement manuel.

## Ce qui est mis en place

* Btrfs compressé, avec un sous-volume pour le système et un pour tes fichiers.
* Chiffrement LUKS2, proposé par défaut. La phrase de passe est demandée à chaque démarrage, avec ton clavier.
* Pare-feu actif, SELinux en mode strict, aucun service d'écoute ajouté.
* Un instantané du système « Installation de Noctis ».

## Vérification des paquets

L'installateur de Fedora ne vérifie pas les signatures RPM lui-même. La clé Noctis ajoute cette vérification : juste
avant l'installation, chaque paquet doit porter une signature de l'une des deux clés épinglées (Fedora 45, dépôt
Hyprland). Un seul paquet non conforme arrête tout. Les empreintes sont dans `/usr/share/noctis/keys/`.

## Après l'installation

Retire la clé, redémarre, tape la phrase de passe du disque, puis ouvre ta session. L'assistant de bienvenue permet de
compléter les réglages ; il peut être fermé sans rien choisir. `noctis doctor` contrôle l'état du système.

Au menu de connexion, la session **Plasma** reste disponible si Hyprland pose problème.

## Processeur graphique NVIDIA

Le pilote libre de Fedora est utilisé par défaut. Le pilote propriétaire est un module optionnel
(`noctis module info nvidia`) : il vient de RPM Fusion et demande d'enregistrer une clé si Secure Boot est activé.
