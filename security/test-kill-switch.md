# Tester les coupures du réseau

Deux outils différents :

| | Coupe-circuit VPN | Coupure d'urgence |
| --- | --- | --- |
| Commande | `noctis vpn killswitch on` | `noctis net kill` |
| Effet | Rien ne sort hors du VPN | Plus rien n'entre ni ne sort |
| Au redémarrage | Conservé, chargé avant le réseau | Disparaît |
| Annuler | `noctis vpn killswitch off` | `noctis net restore` |

Comptez dix minutes. Gardez un terminal ouvert : `noctis vpn killswitch off` et `noctis net restore` fonctionnent sans
réseau, même depuis une console (`Ctrl+Alt+F3`).

## Coupe-circuit VPN

Il faut un VPN WireGuard ou OpenVPN dans NetworkManager. Notez le nom de la carte réseau réelle (`ip -br link`, par
exemple `wlp2s0`), appelée CARTE ci-dessous.

**1. Avant.** Sans VPN : `curl -4 https://ifconfig.co` affiche votre adresse publique. Notez-la.

**2. Activer.**

```
noctis vpn up NOM
noctis vpn killswitch on
noctis vpn status
curl -4 https://ifconfig.co
```

Attendu : l'adresse affichée est celle du VPN.

**3. Forcer une fuite.** Le VPN reste connecté :

```
curl -4 --max-time 5 --interface CARTE https://1.1.1.1
ping -c 2 -I CARTE 1.1.1.1
```

Attendu : les deux échouent. Une réponse est une fuite.

**4. Faire tomber le tunnel.** Dans un premier terminal, observez la carte :

```
sudo tcpdump -ni CARTE 'not arp and not port 67 and not port 68'
```

Dans un second :

```
noctis vpn down
curl -4 --max-time 5 https://1.1.1.1
curl -6 --max-time 5 https://[2606:4700:4700::1111]
resolvectl query fedoraproject.org
```

Attendu : les trois commandes échouent. `tcpdump` ne montre que des paquets vers l'adresse du serveur VPN et des messages
IPv6 de voisinage (`ICMP6, router solicitation` ou `neighbor`).

**5. Redémarrer** sans reconnecter le VPN. Attendu : `curl -4 --max-time 5 https://1.1.1.1` échoue toujours.

**6. Reconnecter.** `noctis vpn up NOM` : Internet revient, avec l'adresse du VPN.

**7. Compter.** `sudo nft list counters table inet noctis_killswitch` : `blocked_out` a augmenté.

**8. Ajouter un VPN.** Un serveur ajouté ou modifié après l'activation reste bloqué, car un programme de votre session
peut créer une connexion sans mot de passe. `noctis vpn killswitch on`, une nouvelle fois, l'autorise.

Si le VPN ne se reconnecte plus, l'adresse de son serveur a pu changer. Désactivez le coupe-circuit, connectez-vous,
réactivez-le.

## Coupure d'urgence

```
ping 1.1.1.1                laissez-le tourner
noctis net kill             dans un autre terminal, ou SUPER+SHIFT+Échap
noctis net status
ip -br link                 aucune interface UP, sauf lo
rfkill list                 toutes les radios « Soft blocked: yes »
sudo nft list table inet noctis_panic
```

Attendu : le ping s'arrête aussitôt. Puis `noctis net restore` : le réseau et le VPN reviennent dans l'état précédent.

Si la commande indique que la coupure n'est pas garantie, débranchez le câble et éteignez la box.

## Tester depuis une autre machine

Le test le plus sûr se fait hors de l'ordinateur : capturez le trafic sur la box ou sur un second appareil qui partage sa
connexion. `tcpdump` sur la machine elle-même ne prouve rien si celle-ci est compromise.

## Ce que cela ne garantit pas

- Le VPN cache votre adresse aux sites, pas votre identité : comptes, cookies et empreinte du navigateur restent.
- Le fournisseur du VPN voit ce que votre fournisseur d'accès voyait.
- L'ordinateur demande toujours une adresse au réseau local (DHCP), qui sait donc qu'il est là.
- Un programme malveillant devenu administrateur peut retirer les règles.

Les mêmes règles sont testées automatiquement dans un laboratoire isolé : `tests/security/test_netns.py`.
