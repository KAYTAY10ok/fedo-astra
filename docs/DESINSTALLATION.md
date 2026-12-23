# Désactiver ou retirer Noctis

Le système reste une Fedora 45 : les paquets, les mises à jour et le noyau viennent de ses dépôts. Les fichiers ajoutés
par Noctis sont listés, avec leur empreinte, dans `/usr/share/noctis/payload.manifest`.

## Ne plus utiliser une partie

| Partie | Commande |
| --- | --- |
| Interface Hyprland | Choisis la session Plasma à l'écran de connexion |
| Animation de démarrage | `noctis boot mode performance` |
| Mises à jour de sécurité automatiques | `noctis update auto off` |
| Blocage hors VPN | `noctis vpn killswitch off` |
| Module optionnel | `noctis module remove <nom>` (retire aussi son dépôt et sa clé s'ils ne servent plus) |
| Réglages personnels | `noctis config reset all` |

## Revenir au thème et au menu de Fedora

```
sudo cp /etc/default/grub.noctis-orig /etc/default/grub
sudo grub2-mkconfig -o /boot/grub2/grub.cfg
sudo plymouth-set-default-theme bgrt -R
sudo rm /etc/sddm.conf.d/10-noctis.conf
sudo firewall-cmd --set-default-zone=FedoraWorkstation
```

## Tout retirer

Si Noctis est installé comme paquet (`rpm -q noctis` donne une version, voir [MISES-A-JOUR.md](MISES-A-JOUR.md)) :

```
sudo dnf remove noctis
sudo rm -f /etc/fwupd/fwupd.conf /etc/security/faillock.conf
sudo dnf reinstall -y fwupd pam
```

Sinon :

```
sudo systemctl disable --now noctis-security.service
sudo firewall-cmd --set-default-zone=FedoraWorkstation
cut -f1 /usr/share/noctis/payload.manifest | sudo xargs -d '\n' rm -f
sudo systemctl daemon-reload
sudo dnf reinstall -y fwupd pam
```

Fais d'abord les commandes de la section précédente et garde une session Plasma ouverte. Deux fichiers appartenant à
des paquets Fedora (`/etc/fwupd/fwupd.conf`, `/etc/security/faillock.conf`) sont remplacés par Noctis ; la dernière commande
ci-dessus recrée leur version d'origine.

Les dossiers `~/.config/hypr` et `~/.config/noctis` restent dans ton compte ; supprime-les si tu n'en veux plus.
