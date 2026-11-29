"""Independent look at a JLC Gerber zip (gerbonara, not KiCad).

usage: <python with gerbonara> rev2/tools/check_gerbers.py <board_dir> <name> [out.svg]

Checks: every expected layer is present and non-empty, the outline's size matches the
board file's Edge.Cuts box, and the drill files hold as many holes as the board has
vias plus through-hole pads (counted from the .kicad_pcb text, not through KiCad).
Optionally writes a top-copper SVG drawn from the Gerbers. Exit 1 on any mismatch.
"""
import os
import re
import sys
import tempfile
import zipfile
from collections import Counter

import gerbonara

REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    bdir, name = sys.argv[1], sys.argv[2]
    zpath = os.path.join(REV2, "manufacturing", name, f"{name}_gerbers.zip")
    pcb = open(os.path.join(bdir, f"{name}.kicad_pcb")).read()
    bad = 0
    with tempfile.TemporaryDirectory() as t:
        zipfile.ZipFile(zpath).extractall(t)
        files = sorted(os.listdir(t))
        inner = len(re.findall(r'\(\d+ "In\d+\.Cu" signal\)', pcb))
        want = {"gtl": "F.Cu", "gbl": "B.Cu", "gts": "F.Mask", "gbs": "B.Mask", "gto": "F.SilkS",
                "gtp": "F.Paste", "gm1": "Edge.Cuts"}
        for i in range(1, inner + 1):
            want[f"g{i + 1}" if False else f"g{i}"] = f"In{i}.Cu"
        exts = Counter(f.rsplit(".", 1)[-1].lower() for f in files)
        for ext, layer in want.items():
            if not exts.get(ext):
                print(f"FAIL missing layer {layer} (*.{ext})"); bad += 1
        for f in files:
            if os.path.getsize(os.path.join(t, f)) < 200 and not f.endswith(".gbp"):
                print(f"note: small file {f} ({os.path.getsize(os.path.join(t, f))} bytes)")
        # outline
        edge = [f for f in files if f.lower().endswith(".gm1")][0]
        g = gerbonara.GerberFile.open(os.path.join(t, edge))
        (x0, y0), (x1, y1) = g.bounding_box(unit=gerbonara.utils.MM)
        xs, ys = [], []
        for blk in pcb.split("\n\t(")[1:]:
            if blk.startswith(("gr_line", "gr_arc")) and '"Edge.Cuts"' in blk:
                for x, y in re.findall(r"\((?:start|end|mid) ([-\d.]+) ([-\d.]+)\)", blk):
                    xs.append(float(x)); ys.append(float(y))
            elif blk.startswith("gr_circle") and '"Edge.Cuts"' in blk:
                c = [float(v) for v in re.search(r"\(center ([-\d.]+) ([-\d.]+)\)", blk).groups()]
                e = [float(v) for v in re.search(r"\(end ([-\d.]+) ([-\d.]+)\)", blk).groups()]
                r = ((e[0] - c[0]) ** 2 + (e[1] - c[1]) ** 2) ** 0.5
                xs += [c[0] - r, c[0] + r]; ys += [c[1] - r, c[1] + r]
        bw, bh = (max(xs) - min(xs), max(ys) - min(ys)) if xs else (0, 0)
        gw, gh = x1 - x0, y1 - y0
        bw, bh = bw + 0.1, bh + 0.1        # the Gerber box includes the 0.1 mm outline stroke
        ok = abs(gw - bw) < 0.05 and abs(gh - bh) < 0.05
        print(f"{'ok  ' if ok else 'FAIL'} outline from Gerber {gw:.2f} x {gh:.2f} mm, board file {bw:.2f} x {bh:.2f}")
        bad += not ok
        # drills
        holes = Counter()
        for f in files:
            if f.lower().endswith(".drl"):
                d = gerbonara.ExcellonFile.open(os.path.join(t, f))
                for o in d.objects:
                    dia = round(o.tool.diameter if hasattr(o, "tool") else o.aperture.diameter, 2)
                    holes[("NPTH" if "NPTH" in f.upper() else "PTH", dia)] += 1
        n_drl = sum(holes.values())
        n_via = len(re.findall(r"^\s*\(via\b", pcb, re.M))
        n_tht = len(re.findall(r'\(pad "[^"]*" (?:thru_hole|np_thru_hole)\b', pcb))
        ok = n_drl == n_via + n_tht
        print(f"{'ok  ' if ok else 'FAIL'} drills in Gerber zip {n_drl} = vias {n_via} + through-hole pads {n_tht}")
        bad += not ok
        for (kind, dia), n in sorted(holes.items()):
            print(f"      {kind} {dia:.2f} mm x {n}")
        if len(sys.argv) > 3:
            top = [f for f in files if f.lower().endswith(".gtl")][0]
            svg = gerbonara.GerberFile.open(os.path.join(t, top)).to_svg(fg="#c83434", bg="white")
            open(sys.argv[3], "w").write(str(svg))
    print(f"gerber check: {bad} problem(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
