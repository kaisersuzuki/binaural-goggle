"""Write JLCPCB manufacturing files for one board.

usage: python3 jlc_outputs.py <board_dir> <name>
  reads  <board_dir>/<name>.kicad_pcb and <board_dir>/netlist.csv
  writes rev2/manufacturing/<name>/: gerbers zip, BOM csv, CPL csv

Settings follow JLCPCB's KiCad export guide: Protel extensions, no X2,
soldermask subtracted from silk, Excellon in mm with PTH and NPTH separate.
"""
import csv
import os
import shutil
import subprocess
import sys
import zipfile
from collections import OrderedDict

REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(args)}\n{r.stdout}{r.stderr}")
    return r.stdout


def layers_for(pcb):
    n = 2
    for line in open(pcb):
        if '"In' in line and ".Cu" in line and "signal" in line:
            n += 1
    inner = [f"In{i}.Cu" for i in range(1, n - 1)]
    return ["F.Cu", *inner, "B.Cu", "F.Paste", "B.Paste", "F.SilkS", "B.SilkS",
            "F.Mask", "B.Mask", "Edge.Cuts"]


def natural(ref):
    import re
    m = re.match(r"([A-Z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def main():
    bdir, name = sys.argv[1], sys.argv[2]
    pcb = os.path.join(bdir, f"{name}.kicad_pcb")
    out = os.path.join(REV2, "manufacturing", name)
    gdir = os.path.join(out, "gerbers")
    shutil.rmtree(gdir, ignore_errors=True)
    os.makedirs(gdir)

    run("kicad-cli", "pcb", "export", "gerbers", "--layers", ",".join(layers_for(pcb)),
        "--no-x2", "--no-netlist", "--subtract-soldermask", "--use-drill-file-origin",
        "-o", gdir + "/", pcb)
    run("kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
        "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
        "--excellon-separate-th",   # unplated holes in their own file, never plated by mistake
        "--drill-origin", "plot", "-o", gdir + "/", pcb)
    for f in os.listdir(gdir):             # drop an empty NPTH file (board with no unplated holes)
        fp = os.path.join(gdir, f)
        if f.endswith(".drl") and not any(l.startswith("T") and "C" in l for l in open(fp)):
            os.remove(fp)
    zpath = os.path.join(out, f"{name}_gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)

    # CPL from the board itself (positions as placed), excluding DNP and no-fit parts.
    pos = os.path.join(out, "pos_raw.csv")
    run("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
        "--exclude-dnp", "--use-drill-file-origin", "-o", pos, pcb)
    parts = OrderedDict()
    with open(os.path.join(bdir, "netlist.csv"), newline="") as f:
        for row in csv.DictReader(f):
            parts.setdefault(row["ref"], row)
    cpl = []
    with open(pos, newline="") as f:
        for r in csv.DictReader(f):
            ref = r["Ref"]
            p = parts.get(ref)
            if p is None:
                sys.exit(f"{ref} on board but not in netlist")
            if p["dnp"]:
                continue
            cpl.append([ref, f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm",
                        "Top" if r["Side"] == "top" else "Bottom", f"{float(r['Rot']):.1f}"])
    os.remove(pos)
    cpl.sort(key=lambda x: natural(x[0]))
    with open(os.path.join(out, f"{name}_cpl.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(cpl)

    # BOM grouped by LCSC number.
    groups = OrderedDict()
    for ref, p in parts.items():
        if p["dnp"]:
            continue
        if not p["lcsc"]:
            sys.exit(f"{ref} is fitted but has no LCSC number")
        groups.setdefault((p["lcsc"], p["value"], p["footprint"]), []).append(ref)
    placed = {c[0] for c in cpl}
    bom_refs = {r for refs in groups.values() for r in refs}
    if placed != bom_refs:
        sys.exit(f"BOM/CPL mismatch: only in CPL {placed - bom_refs}, only in BOM {bom_refs - placed}")
    with open(os.path.join(out, f"{name}_bom.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (lcsc, val, fp), refs in groups.items():
            refs.sort(key=natural)
            w.writerow([val, ",".join(refs), fp.split(":")[1], lcsc])
    print(f"wrote {out}: {len(os.listdir(gdir))} gerber/drill files, "
          f"{len(groups)} BOM lines, {len(cpl)} placements")


if __name__ == "__main__":
    main()
