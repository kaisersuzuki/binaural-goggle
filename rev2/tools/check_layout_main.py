"""Measure the finished main board against main/layout_checklist.md (the [script] items).

usage: <kicad python> rev2/tools/check_layout_main.py [board.kicad_pcb]
Exit 1 on any failed item. Reads the saved board, not the build script's memory.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
import build_main as M  # noqa: E402  (constants only)

T = pcbnew.ToMM
fails = []


def check(ok, item, msg):
    print(f"{'ok  ' if ok else 'FAIL'} [{item}] {msg}")
    if not ok:
        fails.append(item)


def pads(fp, num=None):
    return [p for p in fp.Pads() if num is None or p.GetNumber() == num]


def xy(p):
    v = p.GetPosition()
    return T(v.x), T(v.y)


def gap(a, b):
    """Edge-to-edge distance between two pads (mm), by bisection on Collide."""
    sa, sb = a.GetEffectiveShape(pcbnew.F_Cu), b.GetEffectiveShape(pcbnew.F_Cu)
    if sa.Collide(sb, 0):
        return 0.0
    lo, hi = 0.0, 50.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if sa.Collide(sb, pcbnew.FromMM(mid)):
            hi = mid
        else:
            lo = mid
    return hi


def main():
    pcb = sys.argv[1] if len(sys.argv) > 1 else M.PCB
    b = pcbnew.LoadBoard(pcb)
    fp = {f.GetReference(): f for f in b.GetFootprints()}

    # 1. outline and holes
    bb = b.GetBoardEdgesBoundingBox()
    w, h = T(bb.GetWidth()), T(bb.GetHeight())
    check(abs(w - M.W) < 0.15 and abs(h - M.H) < 0.15, 1, f"outline {w:.2f} x {h:.2f} mm (want {M.W} x {M.H})")
    for i, (hx, hy) in enumerate(M.HOLES, 1):
        f = fp[f"H{i}"]
        e = min(hx - M.X0, M.X1 - hx, hy - M.Y0, M.Y1 - hy) - M.HOLE_D / 2
        check(e >= 1.5, 1, f"H{i} hole edge {e:.2f} mm from the board edge (min 1.5)")

    # 2. connector faces on the bottom edge
    sh = sorted((xy(p)[1] for p in pads(fp["J1"], "SH")))
    e1 = sh[0] + 5.79
    check(abs(e1 - M.Y1) < 0.05, 2, f"J1 USB-C: front shell slot + 5.79 = {e1:.2f} (edge {M.Y1})")
    pegs = [xy(p)[1] for p in pads(fp["J2"], "")]
    e2 = max(pegs) + 4.80
    check(abs(e2 - M.Y1) < 0.05, 2, f"J2 RJ45: pegs + 4.80 = {e2:.2f} (edge {M.Y1})")
    jp = [xy(p)[1] for p in pads(fp["J3"], "")]
    e3 = max(jp) + 1.60                   # front peg is 1.60 behind the body front (6.35 - 4.75)
    check(abs(e3 - M.Y1) < 0.05, 2, f"J3 jack: front peg + 1.60 = {e3:.2f} (edge {M.Y1})")

    # 2b. expansion socket: mouth faces the right edge, body front just inside it
    j4 = fp["J4"]
    face = max(T(g.GetBoundingBox().GetRight()) for g in j4.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab)
    sig = [xy(p)[0] for n in "1234" for p in pads(j4, n)]
    check(0.3 <= M.X1 - face <= 1.2 and max(sig) < face - 2.0, 2,
          f"J4 expansion socket: body front {M.X1 - face:.2f} mm inside the right edge, contacts behind it")
    want = ["GND", "+3V3", "I2C_SDA", "I2C_SCL"]
    got = [pads(j4, n)[0].GetNetname() for n in "1234"]
    check(got == want, 2, f"J4 pins 1-4 = {got} (Qwiic order)")

    # 3. courtyards inside the board, except the connector mouths and the module's antenna area
    for ref, f in fp.items():
        if ref in ("J1", "J2", "J3", "U5") or ref.startswith("H"):
            continue
        cy = f.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount() == 0:
            continue
        r = cy.BBox()
        inside = (T(r.GetLeft()) >= M.X0 and T(r.GetRight()) <= M.X1 and
                  T(r.GetTop()) >= M.Y0 and T(r.GetBottom()) <= M.Y1)
        if not inside:
            check(False, 3, f"{ref} courtyard crosses the board edge")
    check(3 not in fails, 3, "all other courtyards inside the outline")

    # 5. antenna keep-out
    u5 = fp["U5"]
    fab_top = min(T(g.GetBoundingBox().GetTop()) for g in u5.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab)
    check(abs(fab_top - M.Y0) < 0.05, 5, f"module antenna end at y {fab_top:.2f} (top edge {M.Y0})")
    ko = M.KEEPOUT
    bad = []
    for t in b.GetTracks():
        r = t.GetBoundingBox()
        if M.overlap((T(r.GetLeft()), T(r.GetTop()), T(r.GetRight()), T(r.GetBottom())), ko):
            bad.append(f"{t.GetClass()} {t.GetNetname()}")
    for ref, f in fp.items():
        if ref == "U5":
            continue
        for p in f.Pads():
            r = p.GetBoundingBox()
            if M.overlap((T(r.GetLeft()), T(r.GetTop()), T(r.GetRight()), T(r.GetBottom())), ko):
                bad.append(f"{ref} pad {p.GetNumber()}")
    kz = pcbnew.SHAPE_POLY_SET(); kz.NewOutline()
    for x, y in ((ko[0], ko[1]), (ko[2], ko[1]), (ko[2], ko[3]), (ko[0], ko[3])):
        kz.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for layer in z.GetLayerSet().CuStack():
            fill = z.GetFilledPolysList(layer).CloneDropTriangulation()
            fill.BooleanIntersection(kz)
            if fill.Area() > 0:
                bad.append(f"zone {z.GetNetname()} fill on {b.GetLayerName(layer)}")
    check(not bad, 5, "nothing in the antenna keep-out" + ("" if not bad else f": {bad[:5]}"))

    # 6. main current paths are the locked, scripted tracks at full width; routed branches
    #    (TVS/ESD/divider taps, decoupling) may neck down to JLC's 0.15 mm.
    def locked_w(net, layer=None):
        return [T(t.GetWidth()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.IsLocked()
                and t.GetNetname() == net and (layer is None or t.GetLayer() == layer)]
    for net, w, what in (("VBUS", 0.5, "USB-C to U2 IN"), ("+5V_LED", 0.5, "U3 OUT to RJ45 4/5"),
                         ("BUCK_SW", 0.5, "U4 SW to L1")):
        ws = [x for x in locked_w(net) if x >= w]
        check(len(ws) >= 2, 6, f"{net} {what}: {len(ws)} scripted segments at >= {w} mm")
    link = [x for x in locked_w("+5V", pcbnew.B_Cu) if x >= 0.8]
    check(len(link) >= 3, 6, f"+5V U2 to U3 link on B.Cu: {len(link)} segments at 0.8 mm")
    sw = [t for t in b.GetTracks() if t.GetNetname() == "BUCK_SW" and not t.IsLocked()]
    check(not sw, 6, f"BUCK_SW has no routed (narrow) segments ({len(sw)})")
    for net in ("VBUS", "+5V", "+3V3A", "+5V_LED"):
        ws = [T(t.GetWidth()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == net]
        check(min(ws) >= 0.15 - 1e-6, 6, f"{net} narrowest segment {min(ws):.2f} mm (JLC min 0.15)")

    # 7. decoupling, pad edge to pad edge
    dec = [("U5", "2", "C13", 3.0), ("U5", "2", "C12", 5.0), ("U6", "14", "C16", 3.0),
           ("U8", "1", "C18", 3.0), ("U8", "5", "C19", 3.0), ("U4", "4", "C9", 3.0),
           ("L1", "2", "C10", 3.5),
           ("U10", "9", "C35", 5.0),      # tpa6138a2.pdf p14: 2.2 uF on VDD within 5 mm
           ("U2", "6", "C4", 5.0)]        # the bar's stub area keeps parts 2.5 mm off
    # U9: every supply pin has a capacitor on its net within 3 mm
    for p in pads(fp["U9"]):
        if p.GetNetname() in ("+3V3A", "+3V3"):
            caps = [c for c in fp.values() if c.GetReference().startswith("C") and
                    any(q.GetNetname() == p.GetNetname() for q in c.Pads())]
            d = min(gap(p, q) for c in caps for q in c.Pads() if q.GetNetname() == p.GetNetname())
            check(d <= 3.0, 7, f"U9 pin {p.GetNumber()} ({p.GetNetname()}) nearest cap {d:.2f} mm")
    for ref, pin, cap, dmax in dec:
        p = pads(fp[ref], pin)[0]
        q = [x for x in fp[cap].Pads() if x.GetNetname() == p.GetNetname()][0]
        d = gap(p, q)
        check(d <= dmax, 7, f"{ref} pin {pin} to {cap}: {d:.2f} mm (max {dmax})")

    # 7b. ESD parts at their connector
    for d_, conn, net, dmax in (("D3", "J3", "HP_L", 5.0), ("D4", "J3", "HP_R", 5.0),
                                ("U11", "J4", "I2C_SDA", 5.0), ("U11", "J4", "I2C_SCL", 5.0)):
        d = min(gap(p, q) for p in pads(fp[d_]) if p.GetNetname() == net
                for q in pads(fp[conn]) if q.GetNetname() == net)
        check(d <= dmax, 7, f"{d_} to {conn} on {net}: {d:.2f} mm (max {dmax})")

    # 8. buck loop
    pts = [xy(fp[r]) if False else (T(fp[r].GetPosition().x), T(fp[r].GetPosition().y)) for r in ("U4", "L1", "C9")]
    span = max(math.dist(a, c) for a in pts for c in pts)
    check(span <= 10.0, 8, f"buck U4/L1/C9 span {span:.2f} mm (max 10)")

    # 10. partitions: audio left of the LED loop, none inside its box
    import csv
    audio = sorted({r["ref"] for r in csv.DictReader(open(os.path.join(M.MAIN, "netlist.csv")))
                    if r["section"] == "audio"})
    loop = ["J1", "U2", "U3", "J2"]
    lx = min(T(fp[r].GetCourtyard(pcbnew.F_CrtYd).BBox().GetLeft()) for r in loop)
    loop_box = (lx, min(T(fp[r].GetCourtyard(pcbnew.F_CrtYd).BBox().GetTop()) for r in loop), M.X1, M.Y1)
    ax, aref = max((T(fp[r].GetCourtyard(pcbnew.F_CrtYd).BBox().GetRight()), r) for r in audio if r in fp)
    check(ax < lx, 10, f"audio area right edge {ax:.2f} ({aref}) < LED loop left edge {lx:.2f}")

    # 12. USB pair
    lens = {}
    layers = {}
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() in ("USB_DP", "USB_DN"):
            lens[t.GetNetname()] = lens.get(t.GetNetname(), 0) + T(t.GetLength())
            layers.setdefault(t.GetNetname(), set()).add(t.GetLayer())
    d = abs(lens.get("USB_DP", 0) - lens.get("USB_DN", 0))
    # Full speed (12 Mb/s, 4-20 ns edges): a mismatch of a few mm is ~20 ps. The module's USB pins
    # face away from the connector, so the pair is long; 150 mm is still far below one edge length.
    check(d < 10.0 and max(lens.values()) < 150, 12, f"USB D+ {lens.get('USB_DP', 0):.1f} mm, D- {lens.get('USB_DN', 0):.1f} mm, diff {d:.1f}")
    check(layers.get("USB_DP") == layers.get("USB_DN"), 12,
          f"USB pair layers D+ {sorted(b.GetLayerName(x) for x in layers.get('USB_DP', []))}"
          f" D- {sorted(b.GetLayerName(x) for x in layers.get('USB_DN', []))}")

    # 13. fast signals on outer layers only (the inner layers are unbroken planes)
    inner = [t.GetNetname() for t in b.GetTracks()
             if t.GetLayer() in (pcbnew.In1_Cu, pcbnew.In2_Cu) and t.Type() == pcbnew.PCB_TRACE_T]
    check(not inner, 13, "no tracks on the plane layers" + ("" if not inner else f": {set(inner)}"))

    # 14. headphone and attenuator nets inside the audio area
    ar = M.GROUPS["audio"]["region"]
    out = []
    for t in b.GetTracks():
        if t.GetNetname() in ("HP_L", "HP_R", "ATT_L", "ATT_R", "AMP_CL", "AMP_CR",
                              "AMP_INL_N", "AMP_INR_N", "DAC_L", "DAC_R"):
            for p in (t.GetStart(), t.GetEnd()):
                if not (ar[0] - 0.5 <= T(p.x) <= ar[2] + 0.5):
                    out.append(t.GetNetname())
    check(not out, 14, "audio nets stay in the audio strip" + ("" if not out else f": {sorted(set(out))}"))

    print(f"layout check: {len(fails)} failed item(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
