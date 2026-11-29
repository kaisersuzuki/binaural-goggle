"""Build the rev 2 eye board from rev2/eye/netlist.csv.

Stage 1 (default): place parts, route LED power by script, add planes,
export Specctra DSN for Freerouting.
Stage 2 (--import-ses FILE): import the routed session, fill zones, save.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
from pcbtools import Board, read_netlist, write_project_rules, REV2  # noqa: E402

EYE = os.path.join(REV2, "eye")
PCB = os.path.join(EYE, "eye.kicad_pcb")
DSN = os.path.join(EYE, "build", "eye.dsn")

CX, CY = 100.0, 100.0      # board centre on the KiCad sheet
DIA = 34.0                 # board diameter
R_HEX = 7.6                # LED ring radius (= neighbour spacing; courtyards clear at 7.5)
J_OFF = 12.8               # connector centre distance from board centre
CAP_DY = 3.25              # decoupling cap offset below its LED

# LED chain order: in at the top connector, out at the bottom.
# Angles are mathematical (counter-clockwise from +x, y up).
LED_ANGLES = {"D1": 120, "D2": 60,                # top row, left to right
              "D3": 180, "D4": None, "D5": 0,     # middle row
              "D6": 240, "D7": 300}               # bottom row


def led_xy(ref):
    a = LED_ANGLES[ref]
    if a is None:
        return CX, CY
    return (CX + R_HEX * math.cos(math.radians(a)),
            CY - R_HEX * math.sin(math.radians(a)))


def stage1():
    parts = read_netlist(os.path.join(EYE, "netlist.csv"))
    bd = Board(layers=4)
    placed = set()

    def place(ref, x, y, rot=0.0, bottom=False):
        placed.add(ref)
        return bd.place(ref, parts[ref], x, y, rot, bottom)

    # LEDs, all rotated 180 deg: inputs (SDI, CKI) on the left, outputs on the right.
    for i in range(1, 8):
        ref = f"D{i}"
        x, y = led_xy(ref)
        place(ref, x, y, 180)
        # Decoupling cap below the LED: pad 1 (+5V) right, pad 2 (GND) left.
        place(f"C{i}", x, y + CAP_DY, 180)

    # Connectors at the board edge, openings facing outward (footprint opening is local +y).
    place("J1", CX, CY - J_OFF, 180)
    place("J2", CX, CY + J_OFF, 0)

    # Input series links left of J1, optional AC termination right of J1.
    place("R2", CX - 5.6, CY - 11.6, 90)
    place("R3", CX - 6.7, CY - 11.6, 90)
    place("R4", CX + 5.6, CY - 11.0, 90)
    place("C9", CX + 5.6, CY - 12.95, 90)
    place("R5", CX + 6.7, CY - 11.0, 90)
    place("C10", CX + 6.7, CY - 12.95, 90)
    # Bulk cap and plug-ID resistor at the right edge.
    place("C8", CX + 13.2, CY - 2.5, 90)
    place("R1", CX + 13.2, CY + 2.5, 90)

    # Cable pads on the back, in a column at the left edge.
    place("W1", CX - 13.2, CY, 90, bottom=True)
    bd.hide_silk_refs()

    unplaced = set(parts) - placed
    if unplaced:
        raise SystemExit(f"unplaced parts: {sorted(unplaced)}")

    bd.circle_outline(CX, CY, DIA)

    # LED power: pad -> via -> decoupling cap, locked.
    for i in range(1, 8):
        d, c = f"D{i}", f"C{i}"
        x, y = led_xy(d)
        vg = (x - 1.3, y + CAP_DY)
        vp = (x + 1.3, y + CAP_DY)
        bd.track(bd.pad_xy(d, "3"), vg, 0.4, pcbnew.F_Cu, "GND")
        bd.track(vg, bd.pad_xy(c, "2"), 0.4, pcbnew.F_Cu, "GND")
        bd.via(vg, "GND")
        bd.track(bd.pad_xy(d, "4"), vp, 0.4, pcbnew.F_Cu, "+5V")
        bd.track(vp, bd.pad_xy(c, "1"), 0.4, pcbnew.F_Cu, "+5V")
        bd.via(vp, "+5V")

    # Every other power pad: short track to a via into its plane.
    handled = {(f"D{i}", n) for i in range(1, 8) for n in ("3", "4")} | \
              {(f"C{i}", n) for i in range(1, 8) for n in ("1", "2")}
    for ref, fp in bd.fps.items():
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net not in ("GND", "+5V") or (ref, pad.GetNumber()) in handled:
                continue
            px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
            if pad.GetNumber() == "MP":   # connector tabs: via toward the connector body
                fx, fy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
                dx, dy = fx - px, fy - py
            else:                          # elsewhere: via outward from the board centre
                dx, dy = px - CX, py - CY
            n = math.hypot(dx, dy)
            dx, dy = dx / n, dy / n
            bb = pad.GetBoundingBox()
            hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
            reach = abs(dx) * hw + abs(dy) * hh + 0.65
            v = (round(px + dx * reach, 3), round(py + dy * reach, 3))
            layer = pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu
            bd.track((px, py), v, 0.4, layer, net)
            bd.via(v, net)

    # Planes: In1 = GND, In2 = +5V.
    bd.zone_circle(CX, CY, DIA - 0.8, pcbnew.In1_Cu, "GND")
    bd.zone_circle(CX, CY, DIA - 0.8, pcbnew.In2_Cu, "+5V")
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
