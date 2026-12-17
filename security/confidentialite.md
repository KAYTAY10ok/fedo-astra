# Confidentialité : ce qui part de l'ordinateur

Noctis n'envoie rien : pas de télémétrie, pas de compte, pas de serveur à nous. Mais un système à jour parle forcément à
Internet. Voici l'inventaire.

## Désactivé

| Quoi | Vers qui | Fichier |
| --- | --- | --- |
| Statistique hebdomadaire de DNF (`countme`) | Fedora et autres dépôts | `/usr/share/dnf5/repos.override.d/50-noctis-countme.repo` |
| Détection de portail captif, toutes les 5 minutes | Fedora | `/usr/lib/NetworkManager/conf.d/50-noctis.conf` |
| Télémétrie, études et contenus sponsorisés de Firefox | Mozilla | `/etc/firefox/policies/policies.json` |
| Suggestions de recherche à la frappe | Moteur de recherche | même fichier, modifiable dans Firefox |
| Télémétrie de Thunderbird | Mozilla | `/etc/thunderbird/policies/policies.json` |
| Statistiques d'usage de KDE | KDE | `/etc/xdg/PlasmaUserFeedback`, `/etc/xdg/KDE/UserFeedback.conf` |
| Partage des données de microprogrammes sur le réseau local | Voisins de réseau | `/etc/fwupd/fwupd.conf`, service `passim` masqué |
| Dépôt Flatpak ajouté au premier démarrage | Fedora | `flatpak-add-fedora-repos.service.d/50-noctis.conf` |
| LLMNR et mDNS (annonce du nom de l'ordinateur) | Réseau local | `/usr/lib/systemd/resolved.conf.d/50-noctis.conf` |
| Statistiques de .NET, semgrep ; recherche de versions de trivy, grype, gh | Éditeurs | `/etc/profile.d/noctis-privacy.sh` |

Pour revenir sur un réglage, lisez le commentaire en tête du fichier : il indique la marche à suivre.

## Conservé, et pourquoi

| Trafic | Vers qui | Ce que l'autre voit | Pourquoi |
| --- | --- | --- | --- |
| Mises à jour (DNF), chaque jour | Miroirs Fedora, COPR de Hyprland | Adresse IP, version, paquets téléchargés | Un système non corrigé est le premier risque |
| Microprogrammes (fwupd) | LVFS, `fwupd.org` | Adresse IP, version de fwupd | Failles du matériel. Un rapport n'est envoyé que si vous l'acceptez |
| Heure (chrony) | `pool.ntp.org` | Adresse IP | HTTPS et les journaux exigent une heure juste |
| DNS | Le serveur annoncé par le réseau | Tous les noms consultés | Nécessaire. Chiffré seulement si ce serveur le propose |
| Safe Browsing (Firefox) | Google | Adresse IP, fragments d'empreintes, pas les adresses visitées | Arrête les sites piégés |
| Modules, certificats, réglages de Firefox | Mozilla | Adresse IP, version | Corrections de sécurité, certificats révoqués |
| Listes de uBlock Origin | Auteurs des listes | Adresse IP | Le blocage vieillit vite |
| Position (GeoClue), si une application la demande | `beacondb.net` | Réseaux Wi-Fi autour de vous | Service local de Fedora. L'envoi de mesures est coupé par Fedora |

## Seulement quand vous le lancez

`noctis module install` (dépôt ou site indiqué avant l'installation), `noctis-sandbox --setup` (image Fedora),
`freshclam` (signatures ClamAV, service arrêté), trivy et grype (bases de vulnérabilités), npm, pip, cargo, composer
(chaque dépôt voit ce que vous installez), Tor Browser.

## Traces sur l'ordinateur

| Trace | Limite |
| --- | --- |
| Journal système | 1 Go, 3 mois |
| Copies mémoire des programmes plantés | 2 Go, effacées après quelques jours. Elles peuvent contenir des mots de passe |
| Instantanés Btrfs | Un fichier supprimé reste dans les instantanés jusqu'à leur suppression |
| Historique du presse-papiers | Effacé en Verrouillage, ou par `cliphist wipe` |

## Vérifier par vous-même

Qui parle à Internet, en ce moment :

```
ss -tupn state established
```

Tout ce qui part pendant une heure sans rien toucher, sur la carte réelle (`ip -br link`) :

```
sudo timeout 3600 tcpdump -ni CARTE -w /tmp/repos.pcap
tshark -r /tmp/repos.pcap -Y 'dns.flags.response == 0' -T fields -e dns.qry.name | sort | uniq -c | sort -rn
```

Attendu : seulement des noms du tableau « Conservé », plus ceux de vos applications ouvertes.

Les réglages eux-mêmes :

```
dnf5 --dump-repo-config='*' | grep countme            countme = 0 partout
nmcli networking connectivity                         « unknown » : la vérification est coupée
resolvectl status                                     -LLMNR -mDNS, DNSOverTLS=opportunistic
systemctl is-enabled passim.service                   masked
noctis doctor                                         bilan général
```

Dans Firefox, `about:policies` liste les règles actives et `about:telemetry` doit indiquer que l'envoi est désactivé.

## Limites

- Votre fournisseur d'accès voit toujours les adresses contactées, et souvent les noms. Seul un VPN ou Tor change cela.
- `DO_NOT_TRACK=1` est une demande : chaque logiciel est libre de l'ignorer.
- Les modules facultatifs, les sites et les comptes en ligne ont leurs propres règles.
- Cet inventaire vient de la lecture des fichiers livrés par les paquets Fedora 45, pas d'une capture de longue durée sur
  un ordinateur installé. Une mise à jour peut le changer : refaites la mesure ci-dessus.
