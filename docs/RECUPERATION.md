# Récupérer un système qui a un problème

Du plus simple au plus lourd. Aucune de ces étapes n'a besoin d'Internet, sauf indication.

## Le bureau se comporte mal

| Symptôme | Remède |
| --- | --- |
| Un réglage graphique rend l'écran illisible | `SUPER+F7` (profil Ultra Performance) ou `noctis profile apply performance` |
| Les réglages sont devenus incohérents | `SUPER+Entrée`, puis `noctis profile rollback` (état précédent) ou `noctis config reset all` (réglages d'origine, avec sauvegarde) |
| Hyprland ne démarre plus | À l'écran de connexion, choisis la session **Plasma** |
| Plus d'écran de connexion | `Ctrl+Alt+F3`, connecte-toi en texte, puis `sudo systemctl restart sddm` |

Les réglages d'un profil sont validés avant d'être appliqués, et annulés si Hyprland les refuse. Tes fichiers
personnels (`~/.config/hypr/user.lua`) ne sont jamais réécrits.

## Le réseau est coupé

La coupure d'urgence se lève depuis le centre de sécurité, ou dans un terminal :

```
noctis net restore
```

Sans session graphique : `Ctrl+Alt+F3`, connecte-toi, puis
`sudo /usr/libexec/noctis/noctis-tty-net-restore`. La coupure disparaît aussi au redémarrage. Le blocage hors VPN
(kill switch), lui, est conservé au redémarrage : `noctis vpn killswitch off` le retire.

## Une mise à jour a cassé quelque chose

Un instantané est pris avant et après chaque transaction DNF.

1. Au menu de démarrage, choisis un noyau précédent si le système ne démarre pas.
2. `noctis backup list --admin` affiche les instantanés, `noctis backup restore-snapshot <numéro>` prépare le retour,
   effectif au redémarrage. Tes documents (`/home`) ne sont pas touchés.

Un instantané est sur le même disque : il ne protège pas d'une panne ou d'un vol. Pour cela, utilise
`noctis backup external` vers un disque externe.

## Le système ne démarre plus du tout

1. Démarre la clé Noctis, « Dépannage » puis « Réparer un système installé ».
2. Tape la phrase de passe du disque ; l'installateur monte le système dans `/mnt/sysroot`.
3. `chroot /mnt/sysroot`, puis selon le cas :
   * menu de démarrage : `/usr/lib/noctis/install/boot.sh cinematic true` (`false` sans double démarrage) ;
   * chargeur UEFI : `dnf reinstall shim-x64 grub2-efi-x64` (Internet nécessaire) ;
   * configuration complète : `/usr/lib/noctis/install/configure.sh`, sans risque si on la relance : le niveau de sécurité, le coupe-circuit VPN, le pare-feu, les mises à jour automatiques et les comptes ne sont pas réinitialisés, mais les services de base sont réactivés et le thème GRUB réécrit.
4. `exit`, `reboot`.

## Windows ne démarre plus

Son entrée reste dans le menu du firmware (F12 au démarrage). Sinon, avec une clé d'installation Windows :
Réparer l'ordinateur > Dépannage > Invite de commandes, puis `bcdboot C:\Windows`. Si BitLocker demande la clé de
récupération, saisis-la une fois : c'est normal après un changement de démarrage.

## La phrase de passe du disque est oubliée

Les données sont perdues, personne ne peut les déchiffrer. Pour l'éviter, garde une sauvegarde externe, et ajoute une
seconde phrase de secours : `sudo cryptsetup luksAddKey /dev/<partition>`.

## Revenir à une Fedora ordinaire

`noctis` ne remplace aucun paquet Fedora. Voir [DESINSTALLATION.md](DESINSTALLATION.md).
