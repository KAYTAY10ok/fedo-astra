# shellcheck shell=bash
# fastfetch at the size of the terminal. The Noctis logo next to the information needs about 21 lines
# and 90 columns: in a smaller window the screen scrolls, the top of the logo goes and the prompt
# lands against what is left. "ff", or "fastfetch" without arguments, uses the full logo, the small
# one or none, whichever fits, and leaves an empty line before the prompt.
# To show it in every new terminal, or again after "clear", add to ~/.bashrc one or both words:
#   NOCTIS_FETCH="open clear"
[ -n "${BASH_VERSION-}" ] || return 0

# "height width" of a fastfetch logo file, without its colour marks ($1 to $9).
noctis_logo_size() {
  local line height=0 width=0
  while IFS= read -r line || [ -n "$line" ]; do
    line=${line//\$[1-9]/}
    height=$((height + 1))
    ((${#line} > width)) && width=${#line}
  done <"$1"
  echo "$height $width"
}

# Waits until the window keeps the same size: a new window is resized while the compositor places it.
noctis_fetch_settle() {
  local last='' now same=0
  for _ in {1..20}; do
    now=$(stty size 2>/dev/null)
    if [ "$now" = "$last" ]; then same=$((same + 1)); else same=0; fi
    ((same >= 3)) && break
    last=$now
    sleep 0.05
  done
}

noctis_fetch() {
  local themes=/usr/share/noctis/theme/fastfetch lines columns config='' argument previous=''
  local info='' rows=() logo size height width chosen=none
  type -P fastfetch >/dev/null || { echo "fastfetch n'est pas installé." >&2; return 127; }
  if [ ! -t 1 ] || ! read -r lines columns < <(stty size 2>/dev/null); then
    command fastfetch "$@"
    return
  fi
  for argument; do
    { [ "$previous" = --config ] || [ "$previous" = -c ]; } && config=$argument
    previous=$argument
  done
  [ -n "$config" ] || config=${XDG_CONFIG_HOME:-$HOME/.config}/fastfetch/config.jsonc

  # The sizes are those of the Noctis logos, with the padding of the Noctis configurations (one
  # line above and one under, six columns): another logo is left as it is.
  if grep -qs "$themes/noctis.txt" "$config"; then
    # The information is about 20 lines high and 50 columns wide: in a large window, the full logo
    # fits without measuring anything.
    read -r height width < <(noctis_logo_size "$themes/noctis.txt")
    if ((lines >= 32 && columns >= width + 6 + 50)); then
      chosen=$themes/noctis.txt
    else
      info=$(command fastfetch "$@" --logo none --pipe false)
      mapfile -t rows <<<"$info"
      for logo in "$themes/noctis.txt" "$themes/noctis-small.txt"; do
        [ -r "$logo" ] || continue
        read -r height width < <(noctis_logo_size "$logo")
        height=$((height + 2))
        ((${#rows[@]} > height)) && height=${#rows[@]}
        # One more line for the empty one, and one for the prompt.
        if ((height + 2 <= lines && width + 6 + 50 <= columns)); then chosen=$logo; break; fi
      done
    fi
  else
    chosen=''
  fi

  # Autowrap is off while it prints: a line too long for the window is cut, never folded under
  # the logo. The subshell turns it back on even after Ctrl+C.
  (
    trap 'printf "\e[?7h"' EXIT
    trap 'exit 130' INT
    printf '\e[?7l'
    case $chosen in
      '' | "$themes/noctis.txt") command fastfetch "$@" ;;
      none) printf '%s\n' "$info" ;;
      *) command fastfetch "$@" --logo "$chosen" --logo-type file ;;
    esac
  )
  local status=$?
  printf '\n'
  return "$status"
}

case $- in *i*) ;; *) return 0 ;; esac

ff() { noctis_fetch "$@"; }

fastfetch() {
  if [ $# -eq 0 ]; then noctis_fetch; else command fastfetch "$@"; fi
}

# Still the real clear, with its options; fastfetch follows only when NOCTIS_FETCH asks for it.
clear() {
  command clear "$@" || return
  [ $# -eq 0 ] || return 0
  case " ${NOCTIS_FETCH-} " in *" clear "*) noctis_fetch ;; esac
  return 0
}

# Before the first prompt, once ~/.bashrc has set NOCTIS_FETCH. A terminal of a layout preset has
# shown it already (NOCTIS_FETCH_SHOWN).
__noctis_fetch_open() {
  [ -z "${__noctis_fetch_opened-}" ] || return 0
  __noctis_fetch_opened=1
  if [ -n "${NOCTIS_FETCH_SHOWN-}" ]; then
    unset NOCTIS_FETCH_SHOWN
    return 0
  fi
  case " ${NOCTIS_FETCH-} " in *" open "*) noctis_fetch_settle; noctis_fetch ;; esac
  return 0
}

if [[ "$(declare -p PROMPT_COMMAND 2>/dev/null)" == "declare -a"* ]]; then
  PROMPT_COMMAND+=(__noctis_fetch_open)
else
  PROMPT_COMMAND="__noctis_fetch_open${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
fi
