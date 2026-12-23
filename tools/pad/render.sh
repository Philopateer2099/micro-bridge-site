#!/bin/zsh
# Renders every picture of the pad and turns them into the site's layers. About 14 minutes on an M5 Pro.
#   tools/pad/render.sh <work dir> [rest|down|dial|layers|parts ...]
set -e
here=${0:A:h}; site=${here:h:h}; work=${1:?work dir}; shift; parts=(${@:-rest down dial layers parts}) # needs avifenc and ffmpeg
export PAD_SRC=$here; mkdir -p $work
swiftc -O $here/render.swift -o $work/render
py=(uv run -q --with numpy --with pillow python $here/layers.py $work $site)
has() { (( ${parts[(Ie)$1]} )) }
if has rest; then $work/render $work/rest.raw 1440 2400; fi
if has down; then PRESS=2.2 $work/render $work/down.raw 1440 1200; fi
if has dial; then
  win=($($py window))
  for d in {0..35}; do $work/render $work/dial-$((d*10))-up.raw 1440 800 $((45+d*10)) $win; done
  for d in {0..11}; do PRESS=2.2 $work/render $work/dial-$((d*30))-down.raw 1440 800 $((45+d*30)) $win; done
fi
if has layers; then $py; rm -f $work/{pad,pad-s,light,down,dial}.png; fi
# The app's own pictures: python app.py <work dir> <micro-bridge dir> (see app.py)
if has parts; then uv run -q --with numpy --with pillow python $here/parts.py $work $site; fi
