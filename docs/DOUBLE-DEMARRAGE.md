# Installer Noctis à côté de Windows ou d'un autre Linux

Noctis n'écrit que dans l'espace **non alloué**. Il ne supprime, ne déplace et ne réduit aucune partition. C'est donc à
toi de préparer la place depuis Windows : c'est la méthode la plus sûre pour ses fichiers système.

## 1. Préparer Windows

1. **Sauvegarde** tes fichiers sur un autre disque.
2. **BitLocker / chiffrement de l'appareil** : note la clé de récupération
   (<https://account.microsoft.com/devices/recoverykey>, ou `manage-bde -protectors -get C:` dans un terminal
   administrateur). Modifier le démarrage peut amener Windows à la redemander une fois. Tu peux suspendre BitLocker
   pour un seul redémarrage : `Suspend-BitLocker -MountPoint C: -RebootCount 1`.
3. **Démarrage rapide** : Panneau de configuration > Options d'alimentation > Choisir l'action des boutons
   d'alimentation > décoche « Activer le démarrage rapide ». Sinon Windows laisse ses disques dans un état figé.
4. **Réduis le volume** : clic droit sur Démarrer > Gestion des disques > clic droit sur C: > Réduire le volume.
   Libère au moins 40 Go (100 Go conseillés). Laisse l'espace « Non alloué » : ne crée pas de partition.
5. **Éteins complètement** : `shutdown /s /t 0`.

## 2. Installer

Démarre la clé en **UEFI** (comme Windows), choisis « À côté d'un système existant ». L'assistant analyse le disque en
lecture seule et signale :

| Constat | Ce qu'il fait |
| --- | --- |
| Windows ou Linux présent | Affiché avec ses partitions, toutes conservées |
| BitLocker actif | Rappelle de garder la clé de récupération |
| Hibernation ou démarrage rapide | Demande d'éteindre complètement Windows |
| BitLocker, ou partition Windows illisible | Rappelle que l'hibernation n'a pas pu être vérifiée |
| Pas assez d'espace libre | S'arrête et explique comment réduire le volume |
| Installation de Noctis interrompue | S'arrête et nomme les partitions qu'elle a laissées |
| Partition EFI avec moins de 20 Mio libres | S'arrête : les chargeurs seraient tronqués |
| Disque MBR avec quatre partitions principales | S'arrête : aucune partition ne peut être ajoutée |
| Disque sans table de partitions | S'arrête : ce mode a besoin d'un disque déjà partitionné |
| Fedora déjà installée sur ce disque | Avertit, ou s'arrête si elle est chiffrée (voir plus bas) |
| Clé démarrée dans le mauvais mode (BIOS/UEFI) | S'arrête, sinon l'un des deux systèmes ne démarrerait plus |

La partition EFI existante est partagée : Noctis y ajoute son dossier à côté de celui de Microsoft.

### Si une Fedora est déjà installée

Noctis garde l'identité de Fedora, donc son dossier de démarrage (`EFI/fedora`) et son entrée « Fedora » dans le
firmware. Les fichiers de l'ancienne Fedora ne sont pas touchés, mais son chargeur l'est :

* **sur le même disque**, elle se lance depuis le menu de Noctis. Une mise à jour de son chargeur peut ensuite
  reprendre la place de celui de Noctis. Si elle est chiffrée, ce menu ne pourrait pas la trouver : l'assistant refuse ;
* **sur un autre disque**, son entrée « Fedora » disparaît du firmware : choisis son disque dans le menu F12 ;
* **sur un autre disque mais démarrée depuis celui de Noctis** (son dossier `EFI/fedora` est ici, son système
  ailleurs), son chargeur est remplacé et elle ne démarre plus que si le menu de Noctis la trouve, ce qui est
  impossible si elle est chiffrée. L'assistant le signale avant la confirmation.

### Si l'installation est interrompue

Une coupure du réseau ou du courant laisse des partitions dans l'espace que tu avais libéré. Ne réduis pas Windows une
seconde fois : relance la clé, l'assistant nomme ces partitions. Supprime seulement celles-là, depuis la Gestion des
disques de Windows ou le mode expert, puis recommence.

## 3. Choisir le système au démarrage

Ce que l'installation change sur la partition EFI partagée, mesuré sur un disque Windows simulé (essai du
17 décembre 2026) : le dossier `EFI/fedora` est ajouté, le chargeur de secours générique `EFI/Boot/bootx64.efi` est
remplacé par celui de Fedora (comme toute installation de Fedora) et la partition prend le nom « EFI System Partition ».
`EFI/Microsoft`, la partition réservée, la partition Windows et la partition de récupération restent identiques au bit
près, et l'entrée « Windows Boot Manager » du firmware est conservée.

Le menu propose Noctis et Windows. Le délai et le choix par défaut se règlent dans Centre de contrôle > Démarrage, ou
avec `noctis boot menu --timeout 5 --default windows`.

## L'heure

Windows lit l'horloge de l'ordinateur en heure locale, Linux en temps universel. Quand l'assistant trouve un Windows qui
sera conservé, il règle Noctis sur l'heure locale. Si l'heure se décale tout de même (Windows ajouté plus tard, ou mode
expert), exécute `sudo timedatectl set-local-rtc 1`.

## Si un système ne démarre plus

Voir [RECUPERATION.md](RECUPERATION.md). Les deux points à connaître : l'entrée Windows reste toujours accessible
depuis le menu de démarrage du firmware (F12), et `bcdboot C:\Windows` depuis une clé Windows recrée son chargeur.
