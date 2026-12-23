# Éditions

Noctis est un seul projet : un seul dépôt, une seule commande `noctis`, un seul paquet, les mêmes mises à jour. Une
édition n'est pas un autre système. C'est un petit ensemble de réglages posé sur la même base, que l'on active et que
l'on retire.

| Édition | Pour | État |
| --- | --- | --- |
| Standard | L'expérience complète : effets, widgets, profils graphiques | disponible |
| Lite | Un ordinateur d'environ 4 Go de mémoire | disponible |
| KDE | Un bureau proche de KDE d'origine | prévue |
| Serveur | Un point central pour tous les appareils de la maison | prévue |
| Développement PHP | Une machine virtuelle prête à l'emploi | prévue |

Les noms sont provisoires. Le nom affiché d'une édition est le champ `name` de `editions/<id>.json` ; l'identifiant
(`lite`) ne change pas, pour ne pas casser les ordinateurs installés.

## Changer d'édition

```
noctis edition list            # les éditions, et celle qui convient à cet ordinateur
noctis edition apply lite
noctis edition apply standard  # revient en arrière
```

Ou : Réglages → Performances → Édition. Le mot de passe est demandé. Il faut Internet la première fois, pour échanger
un paquet ; sans Internet, le reste est appliqué et l'ancien service continue. Redémarre ensuite quand tu veux.

L'assistant d'installation propose aussi le choix, et conseille Lite sous 6 Go.

## Ce que Lite change

| Élément | Standard | Lite |
| --- | --- | --- |
| Profil graphique | celui que tu as choisi | « Ultra Performance » ; le tien revient avec Standard |
| Modes d'alimentation | `tuned` | `power-profiles-daemon`, mêmes modes, même interface |
| Mémoire compressée (zram) | algorithme par défaut | `zstd`, qui range davantage dans la même place |
| Mise en mémoire compressée | valeurs de Fedora | plus tôt, pour laisser la place aux programmes utilisés |

## Ce que Lite ne change pas

* La sécurité : pare-feu, SELinux, chiffrement, niveaux de sécurité et signatures sont identiques.
* Les logiciels : rien d'autre n'est désinstallé. KDE Plasma reste comme session de secours : il n'occupe aucune
  mémoire tant qu'on ne l'ouvre pas, et le retirer ne libérerait qu'environ 0,5 Gio de disque.
* Tes fichiers. Un réglage que tu aurais écrit toi-même sous le même nom dans `/etc` est conservé et signalé.

Les réglages de mémoire ne sont pas posés si l'ordinateur a un espace d'échange sur disque : ils ne conviennent qu'à zram.

## Ajouter une édition

1. `editions/<id>.json` : nom, description, profil graphique, service d'alimentation.
2. `editions/<id>/files/` : fichiers à poser dans `/etc`. Chacun doit aussi figurer dans `FILES` de
   `helper/noctis_edition.py`, seule liste acceptée par la partie administrateur.
3. `packages/editions/<id>.list` : paquets en plus ou en moins pour une installation neuve.
4. L'identifiant dans `EDITIONS` (`helper/noctis_edition.py`, `installer/assistant/ksgen.py`) et `ORDER`
   (`cli/noctis/edition.py`). Les tests vérifient que ces listes concordent.
