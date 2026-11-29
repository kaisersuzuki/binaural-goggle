#!/bin/bash
# Eye board: build, autoroute signals, import, DRC.
set -euo pipefail
cd "$(dirname "$0")/.."
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
$KPY tools/build_eye.py 2>&1 | { grep -v wxApp || true; }
python3 tools/autoroute.py eye/build/eye.dsn eye/build/eye.ses
$KPY tools/build_eye.py --import-ses eye/build/eye.ses 2>&1 | { grep -v wxApp || true; }
kicad-cli pcb drc --severity-all --refill-zones --format json -o eye/build/drc.json eye/eye.kicad_pcb >/dev/null
python3 tools/drc_summary.py eye/build/drc.json
