# Filtrer ce qui sort

En Quotidien, rien n'est filtré en sortie. Les deux autres niveaux chargent la table nftables `inet noctis_egress`, à côté
de celle de firewalld, sans y toucher.

## Réseau sécurisé

| Autorisé | Port |
| --- | --- |
| DNS, DNS chiffré | 53, 853 |
| HTTPS, HTTP/3 | TCP 443, UDP 443 |
| Heure (NTP, NTS) | UDP 123, TCP 4460 |
| VPN courants | UDP 500, 1194, 4500, 51820 ; TCP 1194 ; ESP |
| Serveurs de vos VPN | le port configuré dans NetworkManager à l'activation du niveau |
| Adresse du réseau | DHCP, découverte des voisins IPv6 |

Le reste est refusé aussitôt : HTTP simple, courrier (IMAP, SMTP), SSH, partages de fichiers, imprimantes, ping.

**Portail captif.** La page de connexion d'un hôtel est souvent en HTTP. Passez en Quotidien, ouvrez une adresse
`http://`, connectez-vous, puis revenez en Réseau sécurisé.

## Verrouillage

Rien ne sort, sauf DHCP et vos règles. Sans règle DNS, aucun nom ne se résout. Avec `LOCKDOWN_ALLOW_VPN`, seules les
adresses des serveurs VPN configurés à l'activation sont joignables, et le nom de ces serveurs reste connu.

Un VPN ajouté ensuite attend un retour en Quotidien (mot de passe), puis une nouvelle activation du niveau.

## Ajouter une exception

| Niveau | Dossier | Appliquer |
| --- | --- | --- |
| Réseau sécurisé | `/etc/noctis/egress.d/` | `noctis security apply secure-network` |
| Verrouillage | `/etc/noctis/lockdown.d/` | `noctis security apply lockdown` |

Créez un fichier terminé par `.conf`, une règle par ligne : `protocole port [destination]`.

```
tcp 22  192.168.1.10      # SSH vers mon serveur
tcp 631 192.168.1.0/24    # imprimantes du réseau local
tcp 993                   # courrier (IMAP chiffré)
tcp 465                   # envoi du courrier
icmp *                    # ping
```

La destination est une adresse ou un réseau, jamais un nom : un nom change d'adresse et se falsifie. Une seule ligne
incorrecte refuse toute la liste, avec le numéro de la ligne ; l'ancienne règle reste en place.

## Voir ce qui est bloqué

```
sudo nft list counters table inet noctis_egress    nombre de paquets refusés
sudo journalctl -k -g noctis-egress -n 30          adresses et ports refusés
sudo nft list table inet noctis_egress             règles réellement chargées
```

Le journal est limité à six lignes par minute, les compteurs comptent tout.

## Savoir quel programme se connecte

Le filtre ne distingue pas les programmes. Pour une vue instantanée : `ss -tupn`. Pour autoriser ou refuser programme par
programme, il existe le module OpenSnitch (`noctis module info opensnitch`, lisez sa notice : ses paquets ne sont pas
signés).

## Limites

- HTTPS est ouvert vers tout Internet : presque tout logiciel malveillant sait l'utiliser.
- Les conteneurs et machines virtuelles qui passent par cet ordinateur suivent les mêmes règles.
- Une connexion ouverte avant le changement de niveau est coupée si le nouveau niveau ne l'autorise pas.
