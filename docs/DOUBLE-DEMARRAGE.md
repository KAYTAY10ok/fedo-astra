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
| Pas assez d'espace libre | S'arrête et explique comment réduire le volume |
| Clé démarrée dans le mauvais mode (BIOS/UEFI) | S'arrête, sinon l'un des deux systèmes ne démarrerait plus |

La partition EFI existante est partagée : Noctis y ajoute son dossier à côté de celui de Microsoft.

## 3. Choisir le système au démarrage

Le menu propose Noctis et Windows. Le délai et le choix par défaut se règlent dans Centre de contrôle > Démarrage, ou
avec `noctis boot menu --timeout 5 --default windows`.

## Si un système ne démarre plus

Voir [RECUPERATION.md](RECUPERATION.md). Les deux points à connaître : l'entrée Windows reste toujours accessible
depuis le menu de démarrage du firmware (F12), et `bcdboot C:\Windows` depuis une clé Windows recrée son chargeur.
