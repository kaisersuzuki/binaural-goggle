"""Check every fitted C-number against its LCSC/EasyEDA record (cached by cpl_corrections.py).

usage: python3 rev2/tools/check_bom.py <board_dir> <boards_to_build>

Per BOM line: the record's manufacturer part number equals the CSV's MPN, the value agrees
(resistance, capacitance, inductance compared as numbers), the package size agrees with the
KiCad footprint (0402/0603/0805), the part is on sale for JLC assembly, and LCSC stock
covers the quantity where EasyEDA reports a stock figure (it often reports 0 for parts that
are in stock, so 0 is shown, not failed). Exit 1 on any mismatch. JLC's assembly stock is
checked on the order page; the counts taken on 2026-11-29 are in design_spec.md section 5.
"""
import csv
import json
import os
import re
import sys
from collections import OrderedDict

REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(REV2, "lib", "easyeda_cache")
MULT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "R": 1, "": 1}


def number(v):
    """'4.7nF' -> 4.7e-9, '1.33k' -> 1330, '820R' -> 820, '10kΩ' -> 1e4, '2.2uH' -> 2.2e-6."""
    v = v.replace("Ω", "").replace("ohm", "").strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([pnuµmkKMR]?)(\d*)\s*[FHΩ]?", v)
    if not m:
        return None
    x = float(m.group(1)) * MULT[m.group(2)]
    if m.group(3):                              # 4k7 style
        x += float("0." + m.group(3)) * MULT[m.group(2)]
    return x


def main():
    bdir, boards = sys.argv[1], int(sys.argv[2])
    lines = OrderedDict()
    for r in csv.DictReader(open(os.path.join(bdir, "netlist.csv"), newline="")):
        if r["dnp"] or not r["lcsc"]:
            continue
        lines.setdefault(r["lcsc"], dict(r, refs=set()))["refs"].add(r["ref"])
    bad = 0
    for lcsc, r in lines.items():
        path = os.path.join(CACHE, f"{lcsc}.json")
        probs = []
        if not os.path.exists(path):
            probs.append("no cached record (run cpl_corrections.py)")
        else:
            d = json.load(open(path))
            if "result" not in d:
                print(f"note {lcsc:9} {r['mpn']:22} not in the EasyEDA library; check on the JLC order page")
                continue
            res = d["result"]
            cp = res["dataStr"]["head"]["c_para"]
            mpn = cp.get("Manufacturer Part", "")
            if mpn.strip().upper() != r["mpn"].strip().upper():
                probs.append(f"MPN {mpn!r} vs CSV {r['mpn']!r}")
            fp = r["footprint"]
            size = re.search(r"_(0402|0603|0805|1206)_", fp)
            alias = {"0402": ("0402", "L1.0-W0.5"), "0603": ("0603", "L1.6-W0.8"),
                     "0805": ("0805", "L2.0-W1.25", "L2.0-W1.2"), "1206": ("1206", "L3.2-W1.6")}
            pk = cp.get("package", "") + " " + res["packageDetail"]["title"]
            if size and not any(a_ in pk for a_ in alias[size.group(1)]):
                probs.append(f"package {cp.get('package')} vs footprint {fp}")
            if r["ref"][0] in "RCL" and r["ref"][1:].isdigit():
                a, b = number(r["value"]), number(cp.get("Value", ""))
                if a is None or b is None or abs(a - b) > 1e-3 * max(abs(a), abs(b)):
                    probs.append(f"value {cp.get('Value')!r} vs CSV {r['value']!r}")
            if not res.get("jlcOnSale", 1):
                probs.append("not on sale for JLC assembly")
            stock = (res.get("lcsc") or {}).get("stock", 0)
            need = len(r["refs"]) * boards
            if 0 < stock < need:                   # EasyEDA often reports 0 for stocked parts
                probs.append(f"LCSC stock {stock} < {need}")
            cls = cp.get("JLCPCB Part Class", "?")
        status = "FAIL" if probs else "ok  "
        bad += bool(probs)
        print(f"{status} {lcsc:9} {r['mpn'][:22]:22} x{len(r['refs']):<2} {cls if not probs or os.path.exists(path) else '':14}"
              f" stock {stock if os.path.exists(path) else '?':>7}  {'; '.join(probs)}")
    print(f"bom check: {len(lines)} lines, {bad} problem(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
