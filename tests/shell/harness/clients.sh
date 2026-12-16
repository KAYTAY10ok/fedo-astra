#!/bin/bash
# Opens a few ordinary windows and a media player so that docks, overview and media have content.
work=$1
foot --app-id=foot -T "~ : bash" --window-size-pixels=820x460 sh -c 'printf "\033[1mnoctis\033[0m ~ \n"; ls -la /etc | head -24; sleep 9999' &
foot --app-id=org.mozilla.firefox -T "Fedora Project — Mozilla Firefox" --window-size-pixels=900x560 sh -c 'sleep 9999' &
foot --app-id=btop -T "btop" --window-size-pixels=760x420 sh -c 'top -d 5' &
track=/var/tmp/noctis-shell-tests/track.flac
[ -e "$track" ] || ffmpeg -loglevel error -f lavfi -i "sine=frequency=220:duration=600" -f lavfi -i "sine=frequency=554:duration=600" \
  -filter_complex "[0][1]amix=inputs=2,tremolo=f=3:d=0.8" -metadata title="Nuit sur la lande" -metadata artist="Les Veilleurs" -metadata album="Solstice" "$track" </dev/null
[ -e "$work/cover.jpg" ] || convert "$work/wallpaper.png" -gravity center -crop 540x540+0+0 +repage "$work/cover.jpg"
mpv --no-config --vid=no --loop --volume=40 --script=/usr/lib64/mpv/mpris.so --cover-art-files="$work/cover.jpg" "$track" >/dev/null 2>&1 </dev/null &
sleep 1.5
