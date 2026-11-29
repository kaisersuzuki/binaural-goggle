#!/bin/bash
# One entry point per board: build, autoroute signals, import, DRC, netlist check, JLC files.
# usage: tools/make_board.sh <eye|jack>   (reads <board>/netlist.csv, runs tools/build_<board>.py)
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
python3 tools/autoroute.py $B/build/$B.dsn $B/build/$B.ses
$KPY tools/build_$B.py --import-ses $B/build/$B.ses 2>&1 | { grep -v wxApp || true; }
# Two DRC gates: kicad-cli's own exit code, and the summary of its report.
DRC_RC=0
kicad-cli pcb drc --exit-code-violations --severity-all --refill-zones --format json \
    -o $B/build/drc.json $B/$B.kicad_pcb >/dev/null || DRC_RC=$?
python3 tools/drc_summary.py $B/build/drc.json
[ "$DRC_RC" -eq 0 ] || { echo "kicad-cli DRC exit $DRC_RC"; exit 1; }
python3 tools/verify_netlist.py $B/$B.kicad_pcb $B/netlist.csv
python3 tools/jlc_outputs.py $B $B
