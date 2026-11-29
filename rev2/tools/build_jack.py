"""Build the rev 2 jack board (goggle end of the cable) from rev2/jack/netlist.csv.

The RJ45 sits on the bottom edge with its opening facing out; the JST-SH
lead to the left eye leaves from the top edge. Same stackup as the eye
board: L2 GND plane, L3 +5V plane.

Stage 1 (default): place parts, draw power stubs, add planes, export DSN.
Stage 2 (--import-ses FILE): import the routed session, fill zones, save.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
from pcbtools import Board, read_netlist, write_project_rules, REV2, pt, mm  # noqa: E402

JACK = os.path.join(REV2, "jack")
PCB = os.path.join(JACK, "jack.kicad_pcb")
DSN = os.path.join(JACK, "build", "jack.dsn")

JX, JY = 100.0, 100.0        # RJ45 origin (centre of its pin field)
W = 28.0                     # board width (1.5 mm of board beside each M2 hole)
EDGE_FROM_JACK = 8.23        # board edge in front of the jack origin (drawing: 4.80 + 3.43)
X0, X1 = JX - W / 2, JX + W / 2
Y1 = JY + EDGE_FROM_JACK     # bottom edge, jack face
Y0 = 86.0                    # top edge, JST side
HOLES = [(JX - 11.4, 104.5), (JX + 11.4, 104.5)]   # M2, beside the jack body
HOLE_D = 2.2


def rect_outline(bd, x0, y0, x1, y1, r=1.0):
    """Rounded-rectangle board outline on Edge.Cuts."""
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(bd.b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        bd.b.Add(s)

    def arc(c, start, angle):
        s = pcbnew.PCB_SHAPE(bd.b)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(pt(*c)); s.SetStart(pt(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        bd.b.Add(s)

    seg((x0 + r, y0), (x1 - r, y0)); seg((x1, y0 + r), (x1, y1 - r))
    seg((x1 - r, y1), (x0 + r, y1)); seg((x0, y1 - r), (x0, y0 + r))
    arc((x1 - r, y0 + r), (x1 - r, y0), 90)
    arc((x1 - r, y1 - r), (x1, y1 - r), 90)
    arc((x0 + r, y1 - r), (x0 + r, y1), 90)
    arc((x0 + r, y0 + r), (x0, y0 + r), 90)


def zone_rect(bd, layer, net, inset=0.4):
    z = pcbnew.ZONE(bd.b)
    z.SetLayer(layer)
    z.SetNet(bd.net(net))
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.2))
    # Thermal spokes on through-hole pins so they solder well; vias and SMD stay solid.
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((X0 + inset, Y0 + inset), (X1 - inset, Y0 + inset),
                 (X1 - inset, Y1 - inset), (X0 + inset, Y1 - inset)):
        ol.Append(mm(x), mm(y))
    bd.b.Add(z)


def mounting_hole(bd, ref, x, y):
    fp = pcbnew.FootprintLoad(
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/MountingHole.pretty",
        "MountingHole_2.2mm_M2")
    fp.SetReference(ref)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    fp.SetBoardOnly(True)
    fp.Reference().SetVisible(False)
    bd.b.Add(fp)
    fp.SetPosition(pt(x, y))


def stage1():
    parts = read_netlist(os.path.join(JACK, "netlist.csv"))
    bd = Board(layers=4)
    placed = set()

    def place(ref, x, y, rot=0.0):
        placed.add(ref)
        return bd.place(ref, parts[ref], x, y, rot)

    place("J1", JX, JY, 0)                 # opening faces +y, out of the bottom edge
    place("J2", JX, Y0 + 3.8, 180)         # opening faces -y, out of the top edge
    place("U1", JX + 8.0, Y0 + 4.0, 0)     # ESD array on the CLK/DAT side (RJ45 pins 1, 3)
    place("C2", JX + 8.0, Y0 + 6.6, 0)     # its VBUS decoupling
    place("C1", JX - 10.0, Y0 + 3.5, 90)   # bulk
    place("R1", JX - 6.5, Y0 + 3.5, 90)    # plug ID, on the pin 8 side
    unplaced = set(parts) - placed
    if unplaced:
        raise SystemExit(f"unplaced parts: {sorted(unplaced)}")
    bd.hide_silk_refs()
    bd.text("JACK r2", JX, Y0 + 3.0, back=True)
    bd.text("TOP: TO LEFT EYE", JX, Y0 + 5.2, back=True)

    rect_outline(bd, X0, Y0, X1, Y1)
    for i, (x, y) in enumerate(HOLES, 1):
        mounting_hole(bd, f"H{i}", x, y)

    # SMD power pads: short track to a via into the plane, pointing away from the
    # part centre (JST tabs: toward the connector body). Through-hole pads reach
    # the planes on their own.
    for ref, fp in bd.fps.items():
        fx, fy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net not in ("GND", "+5V") or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
            if pad.GetNumber() == "MP":
                dx, dy = fx - px, fy - py
            else:
                dx, dy = px - fx, py - fy
            n = math.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            bb = pad.GetBoundingBox()
            hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
            reach = abs(dx) * hw + abs(dy) * hh + 0.65
            v = (round(px + dx * reach, 3), round(py + dy * reach, 3))
            bd.track((px, py), v, 0.4, pcbnew.F_Cu, net)
            bd.via(v, net)

    zone_rect(bd, pcbnew.In1_Cu, "GND")
    zone_rect(bd, pcbnew.In2_Cu, "+5V")
    bd.fill_zones()

    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    bd.save(PCB)
    ok = pcbnew.ExportSpecctraDSN(bd.b, DSN)
    print("saved", PCB, "dsn export:", ok)


def stage2(ses):
    b = pcbnew.LoadBoard(PCB)
    ok = pcbnew.ImportSpecctraSES(b, ses)
    print("ses import:", ok)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(PCB)
    write_project_rules(PCB.replace(".kicad_pcb", ".kicad_pro"))
    print("saved", PCB)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--import-ses":
        stage2(sys.argv[2])
    else:
        stage1()
