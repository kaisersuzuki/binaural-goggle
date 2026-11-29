"""Mechanical checks on a netlist.csv before any board is built.

usage: python3 check_netlist.py <netlist.csv>

1. Each ref has one value, footprint, LCSC number, MPN and DNP flag.
2. Each ref's pin set equals the pad names of its footprint (when the footprint file exists).
3. Lists nets with a single pin (each must be explained) and footprints not yet drawn.
4. Every fitted part has an LCSC number, and none is a C9900... placeholder listing.
5. If gen_netlist.py sits beside the CSV, the CSV equals a fresh run of it.
Exit status is non-zero on a failure in 1, 2, 4 or 5.
"""
import csv
import os
import re
import sys
from collections import defaultdict

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = {"rev2": os.path.join(REV2, "lib", "rev2.pretty")}


def fp_pads(fpid):
    lib, name = fpid.split(":")
    d = LIBS.get(lib) or os.path.join(KICAD_FP, lib + ".pretty")
    path = os.path.join(d, name + ".kicad_mod")
    if not os.path.exists(path):
        return None
    return set(re.findall(r'\(pad "([^"]+)"', open(path).read()))


def main():
    rows = list(csv.DictReader(open(sys.argv[1], newline="")))
    bad = 0
    parts = defaultdict(list)
    for r in rows:
        parts[r["ref"]].append(r)
    nets = defaultdict(list)
    missing_fp = set()
    for ref, rs in parts.items():
        fields = {(r["value"], r["footprint"], r["lcsc"], r["mpn"], r["dnp"]) for r in rs}
        if len(fields) > 1:
            print(f"FAIL {ref}: inconsistent part fields {fields}"); bad += 1
        pins = [r["pin"] for r in rs]
        if len(pins) != len(set(pins)):
            print(f"FAIL {ref}: duplicate pin rows"); bad += 1
        pads = fp_pads(rs[0]["footprint"])
        if pads is None:
            missing_fp.add(rs[0]["footprint"])
        elif pads != set(pins):
            print(f"FAIL {ref}: pins {sorted(set(pins) - pads)} not on footprint, "
                  f"pads {sorted(pads - set(pins))} have no row"); bad += 1
        lcsc, dnp = rs[0]["lcsc"], rs[0]["dnp"]
        if not dnp and not re.fullmatch(r"C\d+", lcsc):
            print(f"FAIL {ref}: fitted part without an LCSC number"); bad += 1
        if lcsc.startswith("C9900"):
            print(f"FAIL {ref}: {lcsc} is a placeholder listing"); bad += 1
        for r in rs:
            if r["net"]:
                nets[r["net"]].append(f"{ref}.{r['pin']}")
    gen = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "gen_netlist.py")
    if os.path.exists(gen):                      # generated CSV: must match a fresh run
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as t:
            fresh = os.path.join(t, "n.csv")
            subprocess.run([sys.executable, gen, fresh], check=True, capture_output=True)
            if open(fresh).read() != open(sys.argv[1]).read():
                print("FAIL netlist.csv differs from gen_netlist.py output: regenerate it"); bad += 1
    for net, members in sorted(nets.items()):
        if len(members) == 1:
            print(f"single-pin net {net}: {members[0]}")
    for fp in sorted(missing_fp):
        users = sorted(ref for ref, rs in parts.items() if rs[0]["footprint"] == fp)
        print(f"footprint not drawn yet: {fp} ({', '.join(users)})")
    nc = sum(1 for r in rows if not r["net"])
    fitted = sum(1 for rs in parts.values() if not rs[0]["dnp"])
    print(f"{len(rows)} pins, {len(parts)} parts ({fitted} fitted), {len(nets)} nets, "
          f"{nc} no-connect pins, {bad} failures")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
