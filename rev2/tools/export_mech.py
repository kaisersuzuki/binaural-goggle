"""Export the mechanical facts of the three rev 2 boards to enclosure/boards.scad.

Run with KiCad's bundled Python (see pcbtools.py). The enclosure is designed only from this
generated file, never from hand-typed board coordinates.

Frame per board: origin at the lower-left corner of the Edge.Cuts bounding box, x right,
y UP (KiCad's y points down, so y_scad = board_height - y_kicad_rel), z up from the board's
top surface, top view. This is a rotation-free change of screen convention, not a mirror:
the picture seen from above is the same as KiCad's top view. assert_handedness() checks it
against facts read independently from the spec (USB-C right of the 3.5 mm jack, knob top right).

Each part gets:
  body  = F.Fab bounding box (the drawn package outline; courtyard if there is no Fab outline)
  cy    = courtyard bounding box
  h     = height above the board top, from the HEIGHTS table (datasheet sources noted there)
Plated through-holes (vias excluded: they are not pads) give the lead positions below the board.
Holes are every NPTH or drilled hole wider than 1.5 mm (mounting holes, pegs, slots).
"""
import os
import sys

import pcbnew

REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REV2, "enclosure", "boards.scad")

# Height above the board top (mm). Sources: drawings in rev2/datasheets unless noted.
HEIGHTS = {
    ("main", "J1"): (3.26, "HRO TYPE-C-31-M-12 side view"),
    ("main", "J2"): (12.6, "Ckmtw R-RJ45R08P-A004 front view 12.6 +-0.2"),
    ("main", "J3"): (6.1, "HRO PJ-320D front view 6.10 (largest reading)"),
    ("main", "SW3"): (24.5, "Alps EC11E18244A5: body 4.5, boss 7 x dia 7, shaft L1 20 from body top"),
    ("main", "SW1"): (1.5, "XKB TS-1187A height code A = 1.5"),
    ("main", "SW2"): (1.5, "XKB TS-1187A height code A = 1.5"),
    ("main", "U5"): (3.35, "Espressif WROOM-1 3.1/3.2 +-0.15"),
    ("main", "J4"): (3.0, "JST SH side entry, about 2.9 (catalogue figure, not in datasheets/)"),
    ("eye", "J1"): (3.0, "JST SH side entry, about 2.9 (catalogue figure, not in datasheets/)"),
    ("eye", "J2"): (3.0, "JST SH side entry, about 2.9 (catalogue figure, not in datasheets/)"),
    ("jack", "J1"): (12.6, "Ckmtw R-RJ45R08P-A004 front view 12.6 +-0.2"),
    ("jack", "J2"): (3.0, "JST SH side entry, about 2.9 (catalogue figure, not in datasheets/)"),
}
VALUE_HEIGHTS = {"SK9822": (1.6, "OPSCO SK9822 drawing 1.6")}
DEFAULT_H = (2.0, "default: chip passives, SOT-23, TSSOP, QFN, SWPA4020S are all under 2.0")


def mm(v):
    return round(pcbnew.ToMM(v), 3)


def layer_bbox(fp, layer):
    box = None
    for g in fp.GraphicalItems():
        if g.GetLayer() != layer or g.GetClass() != "PCB_SHAPE":
            continue
        b = g.GetBoundingBox()
        if box is None:
            box = b
        else:
            box.Merge(b)
    return box


def export(board):
    bd = pcbnew.LoadBoard(os.path.join(REV2, board, board + ".kicad_pcb"))
    eb = bd.GetBoardEdgesBoundingBox()
    # The edge bounding box includes the Edge.Cuts line width; strip it to get the cut line.
    lw = max(d.GetWidth() for d in bd.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts)
    eb.Inflate(-lw // 2)
    x0, y0 = eb.GetX(), eb.GetY()
    w, h = mm(eb.GetWidth()), mm(eb.GetHeight())

    def X(v):
        return round(mm(v - x0), 3)

    def Y(v):
        return round(h - mm(v - y0), 3)

    def rect(b):
        # [x0, y0, x1, y1] in the y-up frame
        return [X(b.GetX()), Y(b.GetBottom()), X(b.GetRight()), Y(b.GetY())]

    parts, holes, tht = [], [], []
    for fp in sorted(bd.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        if fp.IsFlipped():
            sys.exit(f"{board} {ref}: bottom-side part; the enclosures assume single-sided boards")
        cyl = fp.GetCourtyard(pcbnew.F_CrtYd)
        cy = cyl.BBox() if cyl.OutlineCount() else fp.GetBoundingBox(False)
        fab = layer_bbox(fp, pcbnew.F_Fab) or cy
        hh, src = HEIGHTS.get((board, ref)) or VALUE_HEIGHTS.get(fp.GetValue()) or DEFAULT_H
        if not ref.startswith("H"):
            p = fp.GetPosition()
            parts.append((ref, fp.GetValue(), X(p.x), Y(p.y), round(fp.GetOrientationDegrees()),
                          rect(fab), rect(cy), hh, src))
        for pad in fp.Pads():
            d = pad.GetDrillSize()
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                q = pad.GetPosition()
                tht.append((ref, X(q.x), Y(q.y), mm(max(d.x, d.y))))
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or min(d.x, d.y) > pcbnew.FromMM(1.5):
                if pad.GetDrillShape() == pcbnew.PAD_DRILL_SHAPE_CIRCLE or d.x == d.y:
                    q = pad.GetPosition()
                    holes.append((ref, X(q.x), Y(q.y), mm(d.x)))
    # Round Fab outlines mark shafts (encoder): [ref, x, y, r]
    circles = []
    for fp in bd.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_Fab and g.GetClass() == "PCB_SHAPE" and g.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                c = g.GetCenter()
                circles.append((fp.GetReference(), X(c.x), Y(c.y), mm(g.GetRadius())))
    return w, h, mm(bd.GetDesignSettings().GetBoardThickness()), parts, holes, circles, tht


def assert_handedness(data):
    """Independent facts from the spec, so a mirrored export fails here."""
    P = {b: {p[0]: p for p in data[b][3]} for b in data}
    m = P["main"]
    knob = [c for c in data["main"][5] if c[0] == "SW3"][0]
    assert m["J1"][2] > m["J2"][2] > m["J3"][2], "main: USB-C must be right of RJ45, RJ45 right of jack"
    assert m["J1"][3] < 10 and m["J3"][3] < 10, "main: connectors on the bottom edge"
    assert m["SW3"][2] > 50 and m["SW3"][3] > 25, "main: knob in the top-right quarter"
    assert abs(knob[1] - 60.0) < 0.05 and abs(knob[2] - (50 - 14.6)) < 0.05, "main: knob shaft at spec 5 (60.0, 14.6)"
    e = P["eye"]
    assert e["J1"][3] > e["J2"][3], "eye: J1 (IN) on the top edge, J2 (OUT) on the bottom"
    j = P["jack"]
    assert j["J1"][3] < j["J2"][3], "jack: RJ45 on the bottom edge, JST on the top"


def scad_list(v):
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(scad_list(a) for a in v) + "]"
    if isinstance(v, str):
        return '"' + v.replace('"', "'") + '"'
    return repr(v)


def main():
    data = {b: export(b) for b in ("main", "eye", "jack")}
    assert_handedness(data)
    lines = ["// GENERATED by rev2/tools/export_mech.py from the .kicad_pcb files. Do not edit.",
             "// Frame: board lower-left corner, x right, y up, z up from the board top (top view).",
             "// part = [ref, value, x, y, rot, fab[x0,y0,x1,y1], courtyard[x0,y0,x1,y1], height, source]",
             ""]
    for b, (w, h, t, parts, holes, circles, tht) in data.items():
        lines += [f"{b}_w = {w};", f"{b}_h = {h};", f"{b}_t = {t};",
                  f"{b}_holes = {scad_list([list(x) for x in holes])};",
                  f"{b}_circles = {scad_list([list(x) for x in circles])};",
                  f"// plated through-holes (leads below the board): [ref, x, y, drill]",
                  f"{b}_tht = {scad_list([list(x) for x in tht])};",
                  f"{b}_parts = ["]
        lines += [f"  {scad_list(list(p))}," for p in parts]
        lines += ["];", ""]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write("\n".join(lines))
    for b, (w, h, t, parts, holes, circles, tht) in data.items():
        print(f"{b}: {w} x {h} x {t} mm, {len(parts)} parts, {len(holes)} holes")


if __name__ == "__main__":
    main()
