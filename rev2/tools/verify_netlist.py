"""Independent check: pad-to-net on the finished board against netlist.csv.

usage: python3 verify_netlist.py <board.kicad_pcb> <netlist.csv>

Uses kicad-cli's IPC-D-356 export (a separate code path from the build
scripts), so a bug in the build script cannot hide itself. Together with a
DRC run showing zero unconnected items and zero shorts, a clean result means
the copper matches the netlist.
"""
import csv
import os
import subprocess
import sys
import tempfile
from collections import defaultdict


def board_pads(pcb):
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "b.d356")
        subprocess.run(["kicad-cli", "pcb", "export", "ipcd356", "-o", out, pcb],
                       check=True, capture_output=True)
        lines = open(out).read().splitlines()
    long_names = {}
    for ln in lines:                       # NNAME records map truncated names
        if ln.startswith("P  NNAME"):
            key, full = ln[3:].split(None, 1)[0], ln[3:].split(None, 1)[1].strip()
            long_names[key] = full
    pads = defaultdict(set)
    for ln in lines:
        if not ln[:3] in ("317", "327", "367"):
            continue
        net = ln[3:17].strip()
        net = long_names.get(net, net)
        ref = ln[20:26].strip()
        if ref == "VIA":
            continue
        pin = ln[27:31].strip()
        pads[(ref, pin)].add(net)
    return pads


def main():
    pcb, nl = sys.argv[1], sys.argv[2]
    want = {}
    with open(nl, newline="") as f:
        for r in csv.DictReader(f):
            want[(r["ref"], r["pin"])] = r["net"]
    got = board_pads(pcb)
    bad = 0
    for k, net in sorted(want.items()):
        g = got.get(k)
        if net == "":                       # empty net in the CSV = no connect
            net = "N/C"
        if g is None:
            print(f"MISSING on board: {k[0]}.{k[1]} (want {net})"); bad += 1
        elif g != {net}:
            print(f"WRONG NET: {k[0]}.{k[1]} board {sorted(g)} netlist {net}"); bad += 1
    for k, g in sorted(got.items()):
        if k not in want and g != {"N/C"}:
            print(f"EXTRA on board: {k[0]}.{k[1]} {sorted(g)}"); bad += 1
    print(f"{len(want)} netlist pins, {len(got)} board pads, {bad} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
