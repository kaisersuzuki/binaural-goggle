#!/bin/sh
# Render chosen layers of a board to PNG for review.
# usage: render.sh board.kicad_pcb out.png "F.Cu,F.Fab,F.CrtYd,Edge.Cuts" [px]
set -e
pcb=$1; out=$2; layers=${3:-F.Cu,F.Fab,Edge.Cuts}; px=${4:-1000}
tmp=$(mktemp -d)
kicad-cli pcb export pdf --layers "$layers" --mode-single -o "$tmp/r.pdf" "$pcb" >/dev/null 2>&1
pdftoppm -r 400 -png -singlefile "$tmp/r.pdf" "$tmp/r"
magick "$tmp/r.png" -trim +repage -resize "${px}x${px}" "$out"
rm -rf "$tmp"
echo "$out"
