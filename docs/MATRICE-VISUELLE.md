# Des références visuelles à leur réalisation

Les références sont les images de `themeExemple` et les vidéos `Download*.mp4` trouvées sur l'ordinateur. Elles ne sont
pas dans le dépôt. Le chemin n'avait pas été précisé : c'est une déduction, à corriger si d'autres fichiers étaient
attendus.

## Profil « mono » (référence principale : `images.jpg`)

| Élément visible | Réalisation | Réglage |
| --- | --- | --- |
| Fond de montagnes brumeuses, gris | `wallpapers/noctis-nightfall.png`, calculé, original | `noctis wallpaper set` |
| Fenêtres translucides et floues | Opacité et flou du compositeur Hyprland | Centre de contrôle > Transparence et flou |
| Bordures fines gris clair, coins 8 px | `general.border_size`, `decoration.rounding` | Bordures et espaces |
| Moitié gauche : nvtop au-dessus de btop | Vrais terminaux kitty, préréglage `mono-desk` | `noctis session tiles` |
| Moitié droite : cmatrix et grande horloge à pixels | cmatrix et `noctis-clock`, une horloge en terminal | idem |
| Visualiseur en bas à droite | cava, sans trait lorsqu'il n'y a pas de son | idem |
| Barre en petites pastilles, espaces 1 à 4 au centre | `desktop/shell/bar/`, Quickshell | Barre |
| Palette noir, blanc, gris | Palette `mono`, accent facultatif | Couleurs |

## Autres références

| Référence | Élément | Réalisation |
| --- | --- | --- |
| `Download3` | Terminaux en spirale, carrousel en bas d'écran | Disposition dwindle, préréglage `fibonacci-terminals`, `wallpapers/WallpaperPicker.qml` |
| `Download6`, `Download7` | Carrousel incliné avec pastilles de couleur | `desktop/shell/wallpapers/` |
| `Download7` | Tableau de bord : calendrier, grande heure, météo, jauges | `desktop/shell/dashboard/` ; la météo est désactivée au départ |
| `Download7` | Lecteur multimédia avec pochette ronde | `desktop/shell/popups/`, MPRIS. Sans égaliseur : il faudrait EasyEffects, non inclus |
| `Download6`, `Download7` | Verrouillage : horloge, avatar, mot de passe | hyprlock, et thème SDDM `login/sddm/noctis` pour la connexion |
| `Download7` | Lanceur centré avec surbrillance | `desktop/shell/launcher/` |
| `Download` | Variante claire et épurée | Profil `minimal-light` |

## Écarts assumés

* Le menu de démarrage est vertical : GRUB ne sait pas aligner des entrées horizontalement.
* Les images et les logos des vidéos ne sont pas repris, faute de licence. Les fonds et le logo sont originaux.
* Les couleurs vives de certaines vidéos n'apparaissent que si tu choisis « couleurs du fond d'écran » : la demande
  était un univers noir, blanc et gris.
