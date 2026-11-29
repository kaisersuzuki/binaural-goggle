"""Derive JLC placement (CPL) corrections from EasyEDA footprints.

usage: <kicad python> rev2/tools/cpl_corrections.py <board_dir> [<board_dir> ...]

JLC places each part with its EasyEDA footprint. For every (footprint, LCSC number)
on the boards, this fetches that footprint (cached in rev2/lib/easyeda_cache/), and
finds the rotation phi (0/90/180/270) and offset t with  P_easyeda = R(phi) P_kicad + t
for the pad centres, matching pads by name where both footprints use the same names,
otherwise by geometry. Writes rev2/lib/jlc_cpl_corrections.csv; jlc_outputs.py applies
it as  rot_jlc = rot - phi  and  pos_jlc = pos - R(rot_jlc) t.

The fit residual is recorded per part. Polarised parts whose pad names differ between the
two libraries are flagged: geometry alone cannot see a 180-degree polarity swap there, so
those stay on the placement-preview checklist.
"""
import csv
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
from pcbtools import load_fp, REV2  # noqa: E402

CACHE = os.path.join(REV2, "lib", "easyeda_cache")
OUT = os.path.join(REV2, "lib", "jlc_cpl_corrections.csv")
UNIT = 0.254                                   # EasyEDA footprint unit: 10 mil
# Footprints whose pad names differ from EasyEDA's numbers, with the proven correspondence.
PAD_MAP = {
    # design_spec.md section 5: drawing (= EasyEDA) pads 1/2/3/4 are S/T/R1/R2
    "rev2:Jack_3.5mm_PJ-320D-4A_Horizontal": [("S", "1"), ("T", "2"), ("R1", "3"), ("R2", "4")],
}


def easyeda_pads(lcsc):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"{lcsc}.json")
    if os.path.exists(path) and os.path.getsize(path) == 0:
        os.remove(path)                        # an earlier fetch came back empty
    if not os.path.exists(path):
        url = f"https://easyeda.com/api/products/{lcsc}/components?version=6.4.19.5"
        r = subprocess.run(["curl", "-s", "-A", "curl/8.7.1", "-o", path, url], capture_output=True)
        if r.returncode:
            sys.exit(f"fetch failed for {lcsc}")
    try:
        d = json.load(open(path))
    except ValueError:                         # CDN refusal page (rate limit): do not cache
        os.remove(path)
        return None, None, None
    if "result" not in d:
        return None, None, None
    res = d["result"]
    pk = res["packageDetail"]
    h = pk["dataStr"]["head"]
    ox, oy = float(h["x"]), float(h["y"])
    pads = {}
    for s in pk["dataStr"]["shape"]:
        f = s.split("~")
        if f[0] != "PAD":
            continue
        x, y = (float(f[2]) - ox) * UNIT, (float(f[3]) - oy) * UNIT
        pads.setdefault(f[8], []).append((x, y))
    sym = {}                                  # symbol pin name -> pin (= pad) number
    for sh in res["dataStr"]["shape"]:
        if sh.startswith("P~"):
            seg = sh.split("^^")
            num = seg[0].split("~")[3]
            name = seg[3].split("~")[4] if len(seg) > 3 and len(seg[3].split("~")) > 4 else ""
            sym[name.strip().upper()] = num
    return pk["title"], pads, sym


def kicad_pads(fpid):
    fp = load_fp(fpid)
    pads = {}
    for p in fp.Pads():
        if not p.GetNumber() or not (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)):
            continue
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetSize().x <= pcbnew.FromMM(0.7) \
                and p.GetNumber() == "41":
            continue                           # ESP32 thermal vias
        v = p.GetPosition()
        pads.setdefault(p.GetNumber(), []).append((pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)))
    return pads


def rot(p, phi):
    """KiCad rotation by +phi degrees (counter-clockwise on screen, y down)."""
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return (p[0] * c + p[1] * s, -p[0] * s + p[1] * c)


def centroid(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def fit(kp, ep, func=None):
    """Best (phi, t, rms, method). func: [(kicad pad, easyeda pad)] matched by pin function."""
    if func:
        pairs_ = [(k, e) for k, e in func if k in kp and e in ep]
    else:
        pairs_ = [(n, n) for n in sorted(set(kp) & set(ep)) if len(kp[n]) == len(ep[n])]
    by_name = len(pairs_) >= 2 and len(pairs_) >= 0.5 * len(kp)
    best, all_rms = None, []
    for phi in (0, 90, 180, 270):
        if by_name:
            K = [rot(centroid(kp[k]), phi) for k, _ in pairs_]
            E = [centroid(ep[e]) for _, e in pairs_]
            ck, ce = centroid(K), centroid(E)
            t = (ce[0] - ck[0], ce[1] - ck[1])
            d = [math.dist((k[0] + t[0], k[1] + t[1]), e) for k, e in zip(K, E)]
        else:
            K = sorted({(round(x, 3), round(y, 3)) for v in kp.values() for x, y in v})
            E = sorted({(round(x, 3), round(y, 3)) for v in ep.values() for x, y in v})
            K = [rot(p, phi) for p in K]
            ck, ce = centroid(K), centroid(E)
            t = (ce[0] - ck[0], ce[1] - ck[1])
            for _ in range(3):                 # refine on nearest-neighbour pairs
                pairs = [(k, min(E, key=lambda e: math.dist((k[0] + t[0], k[1] + t[1]), e))) for k in K]
                t = (sum(e[0] - k[0] for k, e in pairs) / len(pairs),
                     sum(e[1] - k[1] for k, e in pairs) / len(pairs))
            d = [math.dist((k[0] + t[0], k[1] + t[1]), e) for k, e in pairs]
        rms = math.sqrt(sum(x * x for x in d) / len(d))
        all_rms.append(rms)
        if best is None or rms < best[2] - 1e-6:
            best = (phi, t, rms, ("function" if func else "names") if by_name else "geometry")
    second = sorted(all_rms)[1]
    return best + (second,)


def main():
    seen, pin_names = {}, {}
    for bdir in sys.argv[1:]:
        for r in csv.DictReader(open(os.path.join(bdir, "netlist.csv"), newline="")):
            if r["lcsc"] and not r["dnp"]:
                seen.setdefault((r["footprint"], r["lcsc"]), (bdir, r["ref"]))
                pin_names.setdefault((bdir, r["ref"]), {})[r["pin"]] = r["pin_name"].strip().upper()
    rows, missing = [], []
    for (fpid, lcsc), (bdir, ref) in sorted(seen.items()):
        title, ep, sym = easyeda_pads(lcsc)
        if ep is None:
            missing.append((fpid, lcsc, ref))
            continue
        kp = kicad_pads(fpid)
        func = PAD_MAP.get(fpid)
        names = pin_names.get((bdir, ref), {})
        if ref[0] == "D" and set(names.values()) >= {"K", "A"}:
            # Diodes and LEDs: libraries disagree on which pad is 1, so match K and A by function.
            alias = {"K": ("K", "C", "-", "CATHODE"), "A": ("A", "+", "ANODE")}
            func = []
            for kpad, nm in names.items():
                for a in alias.get(nm, ()):
                    if a in sym:
                        func.append((kpad, sym[a])); break
            if len(func) < 2:
                sys.exit(f"{ref} {lcsc}: EasyEDA symbol pins {sym} give no K/A match")
        phi, t, rms, method, second = fit(kp, ep, func)
        polar = ref[0] in "DUQJ" or ref.startswith("SW")
        flag = "check polarity in preview" if (method == "geometry" and polar) else ""
        if rms > 0.15:
            # A uniform pad-spacing difference between the libraries raises the residual without
            # making the rotation doubtful; the next-best rotation's residual shows which it is.
            why = "pads placed differently from EasyEDA, rotation unambiguous" if second > 1.0 else "AMBIGUOUS"
            flag = (flag + "; " if flag else "") + f"rms {rms:.2f}: {why} (next best {second:.2f})"
        rows.append([fpid, lcsc, title, phi, f"{t[0]:.3f}", f"{t[1]:.3f}", f"{rms:.3f}", f"{second:.3f}",
                     method, ref, flag])
        print(f"{ref:5} {lcsc:9} {fpid.split(':')[1][:34]:34} phi {phi:3}  t ({t[0]:+.3f},{t[1]:+.3f})"
              f"  rms {rms:.3f} {method:8} {flag}")
    for fpid, lcsc, ref in missing:          # no EasyEDA data: use the footprint's consensus
        same = {(r[3], r[4], r[5]) for r in rows if r[0] == fpid}
        if len(same) != 1:
            sys.exit(f"{ref} {lcsc}: no EasyEDA footprint and no single consensus for {fpid}")
        phi, tx, ty = same.pop()
        rows.append([fpid, lcsc, "(not in EasyEDA)", phi, tx, ty, "", "", "consensus", ref,
                     "no EasyEDA footprint; same correction as every other part on this footprint"])
        print(f"{ref:5} {lcsc:9} {fpid.split(':')[1][:34]:34} phi {phi:3}  consensus (no EasyEDA data)")
    rows.sort(key=lambda r: (r[0], r[1]))
    amb = [r for r in rows if "AMBIGUOUS" in r[-1]]
    if amb:
        sys.exit(f"ambiguous rotation for {[r[9] for r in amb]}: needs a pad map")
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["footprint", "lcsc", "easyeda_package", "phi_deg", "tx_mm", "ty_mm",
                    "rms_mm", "next_best_rms_mm", "method", "example_ref", "note"])
        w.writerows(rows)
    print(f"wrote {OUT}: {len(rows)} footprints")


if __name__ == "__main__":
    main()
