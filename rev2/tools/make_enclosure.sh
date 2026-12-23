#!/bin/bash
# Enclosure pipeline: board geometry from the .kicad_pcb files -> clearance gates -> print STLs.
# usage: tools/make_enclosure.sh
# Any failure stops the run, so the STLs cannot drift from a checked design.
set -euo pipefail
cd "$(dirname "$0")/.."
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
E=enclosure
# 1. Board outlines, holes, parts and heights (asserts handedness against spec facts).
$KPY tools/export_mech.py 2>&1 | { grep -v -E 'wxApp|image handler' || true; }

# 2. Clearance gates. Each design must pass, and each planted fault must fail,
#    so a broken gate (always "empty") cannot pass silently.
check()   { python3 tools/scad_check.py "$@"; }
planted() { if python3 tools/scad_check.py "$@" >/dev/null; then echo "GATE BROKEN: planted fault passed: $*"; exit 1; else echo "planted fault caught: $*"; fi; }
check $E/box.scad
planted $E/box.scad -D plant=true
planted $E/box.scad -D drop_cuts=false
planted $E/box.scad -D socket_cut=false
for d in 10 12.5 15; do check $E/pod.scad -D d_diff=$d; done
planted $E/pod.scad -D plant=true
planted $E/pod.scad -D lug_gap=-0.3
planted $E/pod.scad -D insert_flip=true
planted $E/pod.scad -D cap_notch=false
planted $E/pod.scad -D d_diff=10 -D cap_len=6
check $E/jack_holder.scad
planted $E/jack_holder.scad -D plant=true

# 3. Print files (already in print orientation) and preview renders.
mkdir -p $E/stl $E/renders
stl() {  # stl <file.scad> <part> <name> [defines...]
    local f=$1 p=$2 n=$3; shift 3
    openscad --export-format binstl -D "part=\"$p\"" "$@" -o $E/stl/$n.stl $f 2>&1 \
        | { grep -E 'WARNING|ERROR' && exit 1 || true; }
}
stl $E/box.scad tray box_tray
stl $E/box.scad cover box_cover
stl $E/box.scad knob box_knob
stl $E/box.scad fit_coupon box_fit_coupon
for d in 10 12.5 15; do stl $E/pod.scad cup pod_cup_d$d -D d_diff=$d; done
stl $E/pod.scad cap pod_cap
stl $E/pod.scad diffuser pod_diffuser
stl $E/pod.scad plate lens_plate_PLACEHOLDER
stl $E/pod.scad fit_coupon pod_fit_coupon
stl $E/jack_holder.scad tray jack_tray
stl $E/jack_holder.scad cover jack_cover
render() {  # render <file.scad> <part> <name> <camera>
    openscad -D "part=\"$2\"" --imgsize 1000,700 --camera "$4" --autocenter --viewall \
        --colorscheme Tomorrow -o $E/renders/$3.png $1 2>/dev/null
}
render $E/box.scad assembly box_front 0,0,0,60,0,25,200
render $E/box.scad assembly box_back 0,0,0,60,0,205,200
render $E/pod.scad assembly pod 0,0,0,55,0,30,150
render $E/pod.scad plate_assembly lens_plate 0,0,0,35,0,10,400
render $E/jack_holder.scad assembly jack_holder 0,0,0,55,0,25,150
ls $E/stl
echo "enclosure OK"
