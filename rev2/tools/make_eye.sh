#!/bin/bash
# Eye board, one entry point: build, autoroute signals, import, DRC, netlist check, JLC files.
# Any failure stops the run, so the manufacturing files cannot drift from a checked board.
set -euo pipefail
cd "$(dirname "$0")/.."
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
$KPY tools/build_eye.py 2>&1 | { grep -v wxApp || true; }
python3 tools/autoroute.py eye/build/eye.dsn eye/build/eye.ses
$KPY tools/build_eye.py --import-ses eye/build/eye.ses 2>&1 | { grep -v wxApp || true; }
kicad-cli pcb drc --severity-all --refill-zones --format json -o eye/build/drc.json eye/eye.kicad_pcb >/dev/null
python3 tools/drc_summary.py eye/build/drc.json
python3 tools/verify_netlist.py eye/eye.kicad_pcb eye/netlist.csv
python3 tools/jlc_outputs.py eye eye
