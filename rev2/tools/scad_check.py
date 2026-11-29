"""Clearance gate for the OpenSCAD enclosures.

usage: scad_check.py <file.scad> [-D name=value ...]

Renders part="check" (the overlap between an enclosure and the board model it holds).
Pass = OpenSCAD reports "Current top level object is empty." and nothing else went wrong.
Surface contact (a piece thinner than 0.02 mm in some axis, e.g. the board resting on its
standoffs) is listed as contact and allowed. Parts that need clearance are modelled at their
worst-case extent (the knob pushed down by its maximum travel), so touching there is still
within the margin.
Fail = any overlap with volume, which is listed as separate pieces with their bounding boxes (board
frame, mm), or any OpenSCAD warning or error (a typo must not pass as "empty").
Exit 0 pass, 1 fail.
"""
import os
import re
import subprocess
import sys
import tempfile

EMPTY = "Current top level object is empty."


def pieces(stl):
    """Split an ASCII STL into connected pieces (shared vertices) and return their bboxes."""
    tris = []
    with open(stl) as f:
        cur = []
        for line in f:
            line = line.strip()
            if line.startswith("vertex"):
                cur.append(tuple(round(float(v), 4) for v in line.split()[1:4]))
                if len(cur) == 3:
                    tris.append(cur)
                    cur = []
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for t in tris:
        for v in t[1:]:
            parent[find(v)] = find(t[0])
    groups = {}
    for t in tris:
        groups.setdefault(find(t[0]), []).extend(t)
    out = []
    for pts in groups.values():
        xs, ys, zs = zip(*pts)
        out.append(((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))))
    return sorted(out)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    scad, defs = sys.argv[1], sys.argv[2:]
    args = []
    for d in defs:
        if d == "-D":
            continue
        args += ["-D", d]
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "check.stl")
        r = subprocess.run(["openscad", "--export-format", "asciistl", "-D", 'part="check"', *args,
                            "-o", out, scad], capture_output=True, text=True)
        log = r.stdout + r.stderr
        bad = [l for l in log.splitlines() if re.search(r"WARNING|ERROR|Parser error", l)]
        name = os.path.basename(scad) + (" " + " ".join(defs) if defs else "")
        if bad:
            print(f"FAIL {name}: OpenSCAD reported problems:")
            print("\n".join("  " + b for b in bad[:10]))
            return 1
        if EMPTY in log and not os.path.exists(out):
            print(f"PASS {name}: no overlap")
            return 0
        if os.path.exists(out):
            ps = pieces(out)
            flat = [p for p in ps if min(b[1] - b[0] for b in p) < 0.02]
            solid = [p for p in ps if p not in flat]

            def show(lst):
                for (x, y, z) in lst[:40]:
                    print(f"  x {x[0]:7.2f}..{x[1]:7.2f}  y {y[0]:7.2f}..{y[1]:7.2f}  z {z[0]:6.2f}..{z[1]:6.2f}")
            if solid:
                print(f"FAIL {name}: {len(solid)} overlapping piece(s):")
                show(solid)
                return 1
            print(f"PASS {name}: no overlap; {len(flat)} surface contact(s), first 3:")
            show(flat[:3])
            return 0
        print(f"FAIL {name}: no output and no '{EMPTY}' message:\n{log[-800:]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
