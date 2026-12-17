#!/usr/bin/bash
# Rebuild the generated files of the GRUB, Plymouth and SDDM themes (theme.txt, PNG, pf2).
#   dnf install grub2-tools-extra librsvg2-tools ImageMagick rsms-inter-fonts jetbrains-mono-fonts
#   boot/build.sh
#
# GRUB measures icons, rows and fonts in pixels, only positions accept percentages. Two variants
# are therefore generated from the same description: theme.txt, and hidpi/theme.txt for panels
# with 1800 lines or more. /etc/grub.d/42_noctis selects the second one when it applies.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
brand=$here/../branding
grub=$here/grub/noctis
cinematic=$here/plymouth/noctis-cinematic
minimal=$here/plymouth/noctis-minimal
inter=/usr/share/fonts/rsms-inter-fonts
mono=/usr/share/fonts/jetbrains-mono-fonts

for tool in rsvg-convert magick grub2-mkfont; do
  command -v "$tool" > /dev/null || { echo "missing tool: $tool" >&2; exit 1; }
done
for font in "$inter/Inter-Regular.ttf" "$inter/Inter-Medium.ttf" "$inter/InterDisplay-Light.ttf" "$mono/JetBrainsMono-Regular.otf"; do
  [[ -f "$font" ]] || { echo "missing font: $font" >&2; exit 1; }
done

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
rm -rf "$grub"
rm -f "$cinematic"/*.png "$minimal"/*.png
# grub-mkconfig loads every font of <theme>/ and <theme>/f/, so the large sizes live in f/.
mkdir -p "$grub/icons" "$grub/f" "$grub/hidpi/icons" "$cinematic" "$minimal"

# 8-bit RGBA without metadata: the only PNG flavour that every GRUB and Plymouth release decodes.
clean_png() { magick "$1" -strip -define png:exclude-chunks=date,time -define png:compression-level=9 "PNG32:$2"; }
svg_png() { # svg height out
  rsvg-convert --keep-aspect-ratio --height "$2" "$1" -o "$work/raw.png"
  clean_png "$work/raw.png" "$3"
}

# --- GRUB fonts --------------------------------------------------------------------------------
# Latin, general punctuation, currency, arrows, return symbol. Glyphs outside these ranges fall
# back to unicode.pf2, which grub.cfg always loads.
latin=0x20-0x24F,0x2010-0x2027,0x2030-0x203A,0x20AC-0x20AC,0x2190-0x2193,0x21B5-0x21B5
box_drawing=0x2500-0x259F,0x25B2-0x25BC
pf2() { # directory font-file family size [extra ranges]
  local out
  out=$1/$(tr 'A-Z ' 'a-z-' <<< "$3")-$4.pf2
  # grub-mkfont warns about every OpenType feature it does not implement (kerning, ligatures).
  grub2-mkfont --range="$latin${5:+,$5}" --name="$3" --size="$4" --output="$out" "$2" \
    2> >(grep -v 'unsupported font feature' >&2)
  [[ -s "$out" ]]
}

# --- GRUB pixmaps ------------------------------------------------------------------------------
nine_slice() { # out-prefix radius fill border border-width
  local size=$(($2 * 2 + 8)) r=$2 x c
  magick -size "${size}x$size" xc:none -fill "$3" -stroke "$4" -strokewidth "$5" \
    -draw "roundrectangle $(awk "BEGIN{h=$5/2; print h\",\"h,$size-1-h\",\"$size-1-h,$r-h\",\"$r-h}")" "$work/box.png"
  c=$((size - 2 * r))
  x=$((size - r))
  local -A crop=(
    [nw]="${r}x$r+0+0" [n]="${c}x$r+$r+0" [ne]="${r}x$r+$x+0"
    [w]="${r}x$c+0+$r" [c]="${c}x$c+$r+$r" [e]="${r}x$c+$x+$r"
    [sw]="${r}x$r+0+$x" [s]="${c}x$r+$r+$x" [se]="${r}x$r+$x+$x"
  )
  for side in "${!crop[@]}"; do
    magick "$work/box.png" -crop "${crop[$side]}" +repage "$work/slice.png"
    clean_png "$work/slice.png" "$1_$side.png"
  done
}

# GRUB never draws a progress bar lower than a line of text: the visible line is the middle slice,
# between two transparent ones.
progress_line() { # directory thickness
  local side color
  for side in bar_n:none bar_s:none bar_c:#262626 fill_c:#f2f2f2; do
    color=${side#*:}
    magick -size "8x$([[ "$color" == none ]] && echo $((14 * $2 / 4)) || echo "$2")" "xc:$color" "$work/slice.png"
    clean_png "$work/slice.png" "$1/${side%%:*}.png"
  done
}

# GRUB looks for icons/<class>.png, trying the classes of an entry in order:
#   fedora                       BLS entries of this system
#   recovery                     rescue entry (class added by noctis-boot-entry)
#   noctis-performance           /etc/grub.d/42_noctis
#   windows / gnu-linux / osx    os-prober
#   uefi-firmware, firmware      /etc/grub.d/42_noctis
icons() { # directory height
  local pair
  for pair in fedora:noctis noctis:noctis noctis-performance:performance windows:windows linux:linux \
    gnu-linux:linux recovery:recovery firmware:firmware uefi-firmware:firmware uefi:firmware os:drive \
    osx:drive; do
    svg_png "$brand/os-icons/${pair#*:}.svg" "$2" "$1/${pair%%:*}.png"
  done
}

# --- GRUB theme description --------------------------------------------------------------------
# Unselected entries have an invisible frame with the margins of the selected one, otherwise GRUB
# shifts the selected entry down. item_spacing covers both margins plus the visible gap.
theme() { # output mark title item small icon pad gap half-width terminal
  local out=$1 mark=$2 title=$3 item=$4 small=$5 icon=$6 pad=$7 gap=$8 half=$9 term=${10}
  local line=$((pad * 4 / 10))
  cat > "$out" <<THEME
# Noctis GRUB theme. Generated by boot/build.sh, do not edit the copy in /boot.
# "noctis brand set-name" replaces the text of the label whose id is "brand".

title-text: ""
desktop-color: "#000000"
terminal-left: "8%"
terminal-top: "8%"
terminal-width: "84%"
terminal-height: "84%"
terminal-border: "0"
terminal-font: "Noctis Mono Regular $term"
message-font: "Noctis Text Regular $small"
message-color: "#b8b8b8"
message-bg-color: "#000000"

+ image {
  left = 50%-$((mark / 2))
  top = 7%
  width = $mark
  height = $mark
  file = "mark.png"
}

+ label {
  id = "brand"
  left = 0
  top = 7%+$((mark + gap * 2))
  width = 100%
  align = "center"
  font = "Noctis Title Regular $title"
  color = "#f2f2f2"
  text = "Noctis"
}

+ boot_menu {
  left = 50%-$half
  top = 29%
  width = $((half * 2))
  height = 59%
  item_font = "Noctis Text Regular $item"
  item_color = "#8c8c8c"
  selected_item_font = "Noctis Strong Regular $item"
  selected_item_color = "#ffffff"
  item_pixmap_style = "item_*.png"
  selected_item_pixmap_style = "select_*.png"
  icon_width = $icon
  icon_height = $icon
  item_height = $icon
  item_padding = $gap
  item_icon_space = $((gap * 3))
  item_spacing = $((pad * 2 + line))
  scrollbar = true
  scrollbar_width = 4
  scrollbar_thumb = "scroll_*.png"
}

+ progress_bar {
  id = "__timeout__"
  left = 50%-$((half / 2))
  top = 90%-$((line * 4))
  width = $half
  height = $((line * 8))
  show_text = false
  font = "Noctis Text Regular $small"
  bar_style = "bar_*.png"
  highlight_style = "fill_*.png"
}

+ label {
  id = "__timeout__"
  left = 0
  top = 90%+$((gap * 2))
  width = 100%
  align = "center"
  font = "Noctis Text Regular $small"
  color = "#b8b8b8"
  text = "Démarrage automatique dans %d s"
}

+ label {
  left = 0
  top = 96%-$((small / 4))
  width = 100%
  align = "center"
  font = "Noctis Text Regular $small"
  color = "#6e6e6e"
  text = "↑ ↓  choisir      ↵  démarrer      E  modifier      C  console"
}
THEME
}

variant() { # directory font-directory scale mark title item small icon pad gap half-width terminal
  local dir=$1 fonts=$2 scale=$3
  shift 3
  svg_png "$brand/logo/noctis-mark-light.svg" "$1" "$dir/mark.png"
  pf2 "$fonts" "$inter/InterDisplay-Light.ttf" "Noctis Title" "$2"
  pf2 "$fonts" "$inter/Inter-Regular.ttf" "Noctis Text" "$3"
  pf2 "$fonts" "$inter/Inter-Medium.ttf" "Noctis Strong" "$3"
  pf2 "$fonts" "$inter/Inter-Regular.ttf" "Noctis Text" "$4"
  pf2 "$fonts" "$mono/JetBrainsMono-Regular.otf" "Noctis Mono" "$9" "$box_drawing"
  icons "$dir/icons" "$5"
  nine_slice "$dir/select" "$6" "#202020" "#a8a8a8" "$scale"
  nine_slice "$dir/item" "$6" none none 0
  progress_line "$dir" $(($6 * 4 / 10))
  nine_slice "$dir/scroll" 2 "#5c5c5c" "#5c5c5c" 0
  theme "$dir/theme.txt" "$@"
}

variant "$grub" "$grub" 1 84 30 20 15 48 10 6 330 16
variant "$grub/hidpi" "$grub/f" 2 150 54 36 27 88 20 11 600 28

# --- Plymouth images ---------------------------------------------------------------------------
# Drawn larger than needed: the scripts scale them to the height of the screen.
svg() { # height out < svg
  cat > "$work/in.svg"
  svg_png "$work/in.svg" "$1" "$2"
}
for dir in "$cinematic" "$minimal"; do
  svg_png "$brand/logo/noctis-mark-light.svg" 512 "$dir/mark.png"
  svg 96 "$dir/field.png" << 'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 96"><rect x="1.5" y="1.5" width="797" height="93" rx="24" fill="#141414" stroke="#8c8c8c" stroke-width="3"/></svg>
SVG
  svg 64 "$dir/lock.png" << 'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" stroke="#d8d8d8" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"><rect x="13" y="28" width="38" height="28" rx="7"/><path d="M21 28v-7a11 11 0 0 1 22 0v7M32 39v6"/></svg>
SVG
  svg 32 "$dir/bullet.png" << 'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="14" fill="#f2f2f2"/></svg>
SVG
done
svg 8 "$cinematic/fill.png" <<< '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0h8v8H0z" fill="#f2f2f2"/></svg>'
svg 8 "$cinematic/track.png" <<< '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0h8v8H0z" fill="#2c2c2c"/></svg>'

# --- SDDM --------------------------------------------------------------------------------------
svg_png "$brand/logo/noctis-mark-light.svg" 256 "$here/../login/sddm/noctis/logo.png"
# White pixels whose opacity goes from 0 to 3/255, at random.
magick -size 160x160 xc:gray50 -seed 45 +noise Random -colorspace Gray -evaluate multiply 0.0157 "$work/grain.png"
magick -size 160x160 xc:white "$work/grain.png" -alpha off -compose CopyOpacity -composite "$work/raw.png"
clean_png "$work/raw.png" "$here/../login/sddm/noctis/noise.png"
