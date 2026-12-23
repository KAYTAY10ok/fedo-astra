# Mettre à jour Noctis

Fedora se met à jour par ses propres dépôts. Ce document concerne ce que Noctis ajoute : interface, réglages, thèmes,
commande `noctis`. Aucune réinstallation n'est nécessaire.

## Sur un ordinateur déjà installé

Dans un terminal du portable, avec ton compte habituel (le mot de passe est demandé au moment voulu) :

```
git clone --depth 1 https://github.com/KAYTAY10ok/fedo-astra
bash fedo-astra/packaging/install.sh
```

Si `git` est absent : `sudo dnf install git`. Ferme ensuite la session et rouvre-la.

Le script construit le paquet sur place, puis l'installe. La première fois, il transforme les fichiers copiés par
l'installateur en paquet RPM :

* une archive des fichiers actuels est gardée dans `/var/lib/noctis/backups` ;
* avec Btrfs, un instantané est aussi créé avant et après, comme pour chaque installation par DNF ;
* un fichier de `/etc` que tu as modifié est conservé, la nouvelle version est posée à côté avec l'extension `.rpmnew` ;
* `~/.config` n'est pas modifié par le paquet ; les couleurs et les réglages du profil sont recalculés à l'ouverture de session ;
* le nom et le logo personnalisés sont remis en place ;
* l'image de démarrage et le menu GRUB ne sont reconstruits que si leurs fichiers ont changé.

Pour les mises à jour suivantes, tant que le dépôt signé n'est pas activé :

```
git -C fedo-astra pull && bash fedo-astra/packaging/install.sh
```

## Revenir en arrière

Avec Btrfs : `noctis backup list`, puis restaure l'instantané créé avant la mise à jour (voir [RECUPERATION.md](RECUPERATION.md)).
Sans Btrfs, pour retrouver les fichiers d'avant le premier paquet :

```
sudo rpm -e --justdb --noscripts noctis
sudo tar -xzpf /var/lib/noctis/backups/avant-paquet-DATE.tar.gz -C /
```

## Activer les mises à jour par `dnf upgrade`

À faire une seule fois, par le propriétaire du dépôt. Sans cette clé, rien n'est publié et aucun dépôt n'est déclaré
sur les ordinateurs.

1. Sur ton PC, dans WSL ou sous Linux, depuis le dossier du projet : `bash packaging/make-signing-key.sh`. La clé privée ne
   va jamais dans Git ; garde sa copie dans ton gestionnaire de mots de passe.
2. Sur GitHub : *Settings → Pages → Source : GitHub Actions*.
3. Si le script te le demande : *Settings → Secrets and variables → Actions*, secret `NOCTIS_SIGNING_KEY`.
4. Enregistre la clé publique dans Git et envoie-la sur `main`. GitHub construit, teste, signe et publie le paquet.
5. Sur chaque ordinateur, une dernière fois : `git pull` puis `packaging/install.sh`. La clé et le dépôt arrivent avec le paquet.

Ensuite `sudo dnf upgrade` ou `noctis update apply` suffisent. Les mises à jour automatiques ne prennent que les correctifs
de sécurité de Fedora : celles de Noctis attendent que tu les demandes.

Perdre la clé privée oblige à en créer une autre et à refaire l'étape 5 partout.

## Pour les développeurs

| Fichier | Rôle |
| --- | --- |
| `packaging/noctis.spec`, `filelist.py` | Paquet construit depuis le même contenu que l'image d'installation (`build/layout.map`) |
| `packaging/build_rpm.sh` | Construction ; le numéro de version suit la date du dernier commit |
| `packaging/make_repo.sh` | Signature et dépôt de mises à jour |
| `helper/noctis-after-update` | Étapes qui suivent la copie des fichiers ; ce qui échoue est signalé par `noctis doctor` |
| `tests/packaging/migration.sh` | Scénario complet dans un conteneur Fedora 45 jetable |

L'image d'installation copie encore les fichiers sans paquet : après une installation neuve, lance une fois `packaging/install.sh`.
