#!/bin/bash
# One entry point per board: build, autoroute signals, import, DRC, netlist check, JLC files.
# usage: tools/make_board.sh <main|eye|jack>   (reads <board>/netlist.csv, runs tools/build_<board>.py)
# Any failure stops the run, so the manufacturing files cannot drift from a checked board.
set -euo pipefail
cd "$(dirname "$0")/.."
B=${1:?usage: make_board.sh <board>}
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
# Netlist sanity, then the schematic drawn from it and checked by kicad-cli's own export + ERC.
python3 tools/check_netlist.py $B/netlist.csv
python3 tools/gen_schematic.py $B
python3 tools/check_schematic.py $B 2>&1 | { grep -v Fontconfig || true; }
$KPY tools/build_$B.py 2>&1 | { grep -v wxApp || true; }
# Router arguments (plane nets, wider net classes) per board, if the board needs any.
ARGS=""; [ -f $B/autoroute.args ] && ARGS=$(cat $B/autoroute.args)
# Freerouting is not deterministic. A routing that passed every gate below is kept in
# <board>/routing/ with a fingerprint of its input, and reused while that input is unchanged,
# so a rebuild gives the same copper. Part values are left out of the fingerprint: they do not
# change copper. REROUTE=1 forces a new routing.
SIG=$( { grep -v -E '^\(pcb |host_version' $B/build/$B.dsn | sed -E 's/\(PN [^)]*\)//'; echo "$ARGS"; } | shasum -a 256 | cut -d' ' -f1)
RC=0
if [ -z "${REROUTE:-}" ] && [ "$(cat $B/routing/$B.sha256 2>/dev/null)" = "$SIG" ]; then
    cp $B/routing/$B.ses $B/build/$B.ses; echo "routing: reused the checked session in $B/routing/"
else
    python3 tools/autoroute.py $B/build/$B.dsn $B/build/$B.ses $ARGS || RC=$?
fi
# Exit 3 = Freerouting left connections open (a plane may close them): DRC decides. Else stop.
[ "$RC" -eq 0 ] || [ "$RC" -eq 3 ] || { echo "autoroute failed (exit $RC)"; exit 1; }
$KPY tools/build_$B.py --import-ses $B/build/$B.ses 2>&1 | { grep -v wxApp || true; }
# Two DRC gates: kicad-cli's own exit code, and the summary of its report.
DRC_RC=0
kicad-cli pcb drc --exit-code-violations --severity-all --refill-zones --format json \
    -o $B/build/drc.json $B/$B.kicad_pcb >/dev/null || DRC_RC=$?
python3 tools/drc_summary.py $B/build/drc.json
[ "$DRC_RC" -eq 0 ] || { echo "kicad-cli DRC exit $DRC_RC"; exit 1; }
python3 tools/verify_netlist.py $B/$B.kicad_pcb $B/netlist.csv
# Board-specific layout checklist, where one exists (main/layout_checklist.md).
if [ -f tools/check_layout_$B.py ]; then
    $KPY tools/check_layout_$B.py 2>&1 | { grep -v wxApp || true; }
fi
# DRC, netlist and layout gates passed: keep this routing.
mkdir -p $B/routing; cp $B/build/$B.ses $B/routing/$B.ses; echo "$SIG" > $B/routing/$B.sha256
python3 tools/jlc_outputs.py $B $B
# Order quantity and assembly type, then the BOM against LCSC/EasyEDA records.
# order.args: <pcb_qty> <pcba_qty> <standard|economic>
read QTY PCBA ASM < $B/order.args
python3 tools/check_bom.py $B $PCBA
python3 tools/order_sheet.py $B $B $QTY $PCBA $ASM
# Renders of this exact build, for review: 3D views and a copper image.
R=manufacturing/$B/renders; mkdir -p $R
kicad-cli pcb render --side top --background opaque -w 1600 -h 1100 --quality high -o $R/${B}_top.png $B/$B.kicad_pcb >/dev/null 2>&1
kicad-cli pcb render --side bottom --background opaque -w 1600 -h 1100 --quality high -o $R/${B}_bottom.png $B/$B.kicad_pcb >/dev/null 2>&1
kicad-cli pcb render --side top --rotate "-50,0,30" --perspective --background opaque -w 1600 -h 1100 --quality high -o $R/${B}_iso.png $B/$B.kicad_pcb >/dev/null 2>&1
sh tools/render.sh $B/$B.kicad_pcb $R/${B}_copper.png "F.Cu,B.Cu,F.SilkS,Edge.Cuts" 1600 >/dev/null
# Independent Gerber parse (needs gerbonara: set GERBER_PY to a python that has it).
if [ -n "${GERBER_PY:-}" ]; then
    $GERBER_PY -W ignore tools/check_gerbers.py $B $B | grep -v "^      "
else
    echo "gerber check skipped: set GERBER_PY to a python with gerbonara"
fi
