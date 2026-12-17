# Les niveaux de sécurité

Noctis a trois niveaux. Ils valent pour tout l'ordinateur et ne dépendent pas des profils graphiques.

| Niveau | Quand | Ce qui sort | Ce qui entre |
| --- | --- | --- | --- |
| **Quotidien** (`daily`) | Chez soi, usage courant | Tout | Rien |
| **Réseau sécurisé** (`secure-network`) | Hôtel, gare, école, partage de connexion | DNS, heure, HTTPS, VPN | Rien |
| **Verrouillage** (`lockdown`) | Situation à risque | Seulement votre liste | Rien, sans réponse |

```
noctis security current                 niveau actif et état réel
noctis security list                    description et limites de chaque niveau
noctis security apply secure-network    changer de niveau
```

Durcir est immédiat. Assouplir demande le mot de passe d'un administrateur. Le choix est conservé au redémarrage, et les
règles sont chargées avant que le réseau ne démarre. Restaurer un instantané ne l'assouplit pas : le niveau le plus strict
des deux et le coupe-circuit VPN sont conservés.

## Ce que change chaque niveau

| | Quotidien | Réseau sécurisé | Verrouillage |
| --- | --- | --- | --- |
| Zone du pare-feu | `noctis` | `noctis` | `noctis-lockdown` |
| Sortie | libre | [filtrée](egress.md) | liste blanche, vide au départ |
| Adresse Wi-Fi (MAC) | une par réseau, stable | nouvelle à chaque connexion | nouvelle à chaque connexion |
| Nom de l'ordinateur transmis au réseau | oui | non | non |
| Recherche d'imprimantes | si vous l'activez | non | non |
| Wi-Fi, Bluetooth, modem | permis | permis | éteints, sauf exception |
| Nouveau périphérique USB | accepté | accepté | refusé |
| Montage automatique des clés | oui | oui | non |
| Historique du presse-papiers | conservé | conservé | effacé |
| Impression, serveur SSH | inchangés | inchangés | arrêtés |
| Mises à jour de sécurité automatiques | oui, sauf si vous les avez désactivées | de même | suspendues |

Les périphériques USB déjà branchés continuent de fonctionner en Verrouillage.

## Réglages

`/etc/noctis/security-options.conf`, puis appliquer de nouveau le niveau :

| Option (`yes` ou `no`) | Effet |
| --- | --- |
| `LAN_DISCOVERY` | Quotidien : trouver les imprimantes et appareils du réseau local |
| `LOCKDOWN_ALLOW_WIFI`, `_BLUETOOTH`, `_WWAN` | Verrouillage : garder cette radio |
| `LOCKDOWN_ALLOW_VPN` | Verrouillage : garder les VPN configurés à l'activation |
| `LOCKDOWN_OFFLINE` | Verrouillage : couper aussi le câble |

## Coupure d'urgence

`SUPER+SHIFT+Échap`, ou `noctis net kill` : le filtre de paquets ferme tout, puis les liaisons et les radios s'éteignent.
`noctis net restore` rétablit l'état précédent. La coupure d'urgence disparaît au redémarrage, pas le niveau de sécurité.

Le coupe-circuit VPN est autre chose : voir [test-kill-switch.md](test-kill-switch.md).

## Ouvrir un fichier douteux

Aucun niveau ne protège d'un fichier piégé que vous ouvrez vous-même. `noctis-sandbox` sert à cela :

| | Machine jetable (par défaut) | Mode léger (`--light`) |
| --- | --- | --- |
| Isolation | Machine virtuelle, détruite à la fermeture | Programme enfermé (bubblewrap) |
| Noyau | Le sien | Celui de votre ordinateur |
| Réseau | Aucun ; `--net isolated` ou `--net nat` sur demande | Aucun |
| Vos fichiers | Une copie de ceux que vous donnez, en lecture seule | Ceux que vous donnez, en lecture seule |
| Pour | Un fichier réellement suspect, un programme | Lire un document sans lui faire confiance |

```
noctis-sandbox --setup            une fois : télécharge et vérifie l'image Fedora (10 Go libres nécessaires)
noctis-sandbox facture.docx       ouvre dans une machine jetable
noctis-sandbox --light cours.pdf  lecture immédiate
```

Dans Dolphin : clic droit, « Ouvrir à l'écart ». Pour quitter la machine : clic droit sur son bureau, « Fermer et tout
effacer ». Rien ne peut en ressortir.

## Ce que ces niveaux ne font pas

- **Ce n'est pas Qubes OS.** Vos applications partagent le même noyau, le même compte et le même bureau. Un programme
  malveillant lancé sous votre compte lit vos documents, quel que soit le niveau.
- Le filtre connaît les ports et les adresses, pas le contenu. Un programme qui envoie vos données en HTTPS passe en
  Quotidien et en Réseau sécurisé.
- Un administrateur compromis ou un noyau compromis défait tout.
- Un disque non chiffré se lit depuis un autre ordinateur : le chiffrement se choisit à l'installation.
- USBGuard identifie un périphérique par ce qu'il déclare. Il arrête une clé inconnue, pas un clone exact.

## Vérifier

```
noctis doctor                              bilan général
sudo firewall-cmd --get-active-zones       zone de chaque interface
sudo nft list tables                       tables « noctis_… » chargées
systemctl status noctis-security.service   chargement au démarrage
```
