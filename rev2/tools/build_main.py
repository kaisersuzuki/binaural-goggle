"""Build the rev 2 main board from rev2/main/netlist.csv.

Coordinates in mm, board top-left at (X0, Y0), y down. Connectors sit on the
bottom edge; the ESP32 antenna on the top edge. Every mechanical choice is a
named constant here; layout_checklist.md says how each is checked.

Stage 1 (default): place parts, draw locked power copper, add planes, export DSN.
Stage 2 (--import-ses FILE): import the routed session, fill zones, save.
Stage --place-only: stop after placement (for renders while iterating).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew  # noqa: E402
from pcbtools import Board, read_netlist, write_project_rules, REV2, pt, mm  # noqa: E402

MAIN = os.path.join(REV2, "main")
PCB = os.path.join(MAIN, "main.kicad_pcb")
DSN = os.path.join(MAIN, "build", "main.dsn")

# ---------------------------------------------------------------- mechanics
X0, Y0, W, H = 100.0, 100.0, 70.0, 50.0
X1, Y1 = X0 + W, Y0 + H                 # bottom edge Y1 is the connector edge
CORNER_R = 1.0
HOLES = [(X0 + 2.7, Y0 + 8.4), (X1 - 2.8, Y0 + 2.8), (116.0, Y1 - 10.5), (154.5, Y1 - 2.7)]   # H1 below the antenna keep-out
HOLE_D = 2.2                             # M2

# Connector edge offsets, from footprint origin to the board edge (layout_checklist 2).
USBC_EDGE = -3.13 + 5.79                 # front shell slot centre + 5.79 (HRO drawing) = 2.66
RJ45_EDGE = 3.43 + 4.80                  # pegs 3.43 behind origin, edge 4.80 in front (Ckmtw)
JACK_EDGE = 6.35                         # body front 6.35 from origin (rotated 90: mouth +y)

ESP_X, ESP_Y = 128.0, Y0 + 12.8          # module origin; antenna end (y -12.8) on the top edge
J1_X, J2_X, J3_X = 163.5, 142.0, 108.0
J4_X, J4_Y = X1 - 3.35, 127.6            # expansion socket, mouth through the right wall
ENC_X, ENC_Y = 157.5, 122.1              # pin A; rotated 90: shaft at (+2.5, -7.5)

# Antenna keep-out from the module footprint (local y -27.75..-6.75, x +-24).
KEEPOUT = (ESP_X - 24.0, Y0, ESP_X + 24.0, ESP_Y - 6.75)

# ---------------------------------------------------------------- placement
# Fixed parts: ref -> (x, y, rotation).
FIXED = {
    "U5": (ESP_X, ESP_Y, 0),
    "J1": (J1_X, Y1 - USBC_EDGE, 0),
    "J2": (J2_X, Y1 - RJ45_EDGE, 0),
    "J3": (J3_X, Y1 - JACK_EDGE, 90),
    "SW3": (ENC_X, ENC_Y, 90),
    # audio strip, left edge
    "U8": (104.6, 135.3, 0),             # audio LDO low in the strip, close to the +5V trunk
    "U9": (110.5, 118.0, 0),
    "U10": (110.5, 130.5, 0),
    # power corner, right
    "U2": (162.5, 134.5, 0),
    "U4": (154.0, 128.5, 0),
    "L1": (154.5, 135.0, 0),
    "U3": (147.5, 131.0, 0),
    "D1": (167.9, 139.2, 90),            # TVS beside the USB-C VBUS pads (pad 1 = cathode at the bottom)
    "R5": (164.6, 134.28, 270),          # ILM resistor right at U2 pin 9 (prewired)
    "C8": (139.6, 133.6, 180),           # +5V_LED bulk, beside RJ45 pins 4/5 (pad 1 on the right)
    "U1": (155.5, 141.6, 0),
    # LED buffer, ESD, buttons: middle strip between jack and RJ45
    "U6": (125.0, 132.0, 0),
    "C16": (130.15, 132.55, 0),          # U6 decoupling, clear of the GND via of U7
    "U7": (132.0, 129.5, 90),
    "SW1": (119.5, 146.0, 0),
    "SW2": (128.0, 146.0, 0),
    "D2": (149.5, 112.0, 90),
    # expansion socket and its ESD array, right edge
    "J4": (J4_X, J4_Y, 90),
    "U11": (161.2, 127.7, 90),
    "C4": (167.4, 133.0, 0),             # U2 output capacitor, below the socket
    "C42": (163.2, 130.9, 0),            # socket supply capacitor
    "TP9": (101.6, 141.2, 0),            # HP_R, left of the jack
    "TP5": (143.3, 133.55, 0),           # on the scripted +5V_LED path
}

# Corridors kept free of passives for the scripted paths (prewires).
RESERVED = [(140.8, 132.7, 149.2, 135.0),           # U3 OUT -> RJ45 pins 4/5
            (160.4, 136.6, 162.6, 143.0),           # VBUS: J1 -> U2 IN, F.Cu
            (160.4, 141.5, 166.6, 142.9),           # VBUS: J1 pad bar on B.Cu, vias
            (131.2, 131.3, 132.8, 133.3),           # U7: room for its GND via
            (159.6, 124.6, 162.9, 131.2),           # U11: room for its plane vias
            (152.2, 129.9, 153.7, 133.3)]           # BUCK_SW: U4 pin 3 -> L1 pin 1
for _r in ("U2", "U3"):                               # eFuse bar stubs and their vias
    _x, _y, _ = FIXED[_r]
    RESERVED.append((_x - 1.15, _y - 2.5, _x + 1.15, _y + 2.5))

# Passive groups: region (x0, y0, x1, y1) and the parts whose pads they attach to.
GROUPS = {
    "audio": dict(region=(X0 + 0.3, ESP_Y - 6.5, 118.8, 137.3), anchors=["U8", "U9", "U10", "J3"]),
    "usb": dict(region=(150.4, 124.0, X1 - 0.3, Y1 - 0.3), anchors=["J1", "U1", "D1", "U2"]),
    "efuse": dict(region=(150.4, 124.0, X1 - 0.3, Y1 - 0.3), anchors=["U2"]),
    "buck": dict(region=(150.4, 124.0, X1 - 0.3, Y1 - 0.3), anchors=["U4", "L1"]),
    "ledsw": dict(region=(134.0, 126.3, 152.0, 135.0), anchors=["U3", "J2"]),
    "esp": dict(region=(112.5, 106.2, 152.6, 149.7), anchors=["U5", "SW1", "SW2", "D2"]),
    "led": dict(region=(113.0, 126.3, 138.0, 149.7), anchors=["U6", "U7", "J2"]),
    "knob": dict(region=(139.0, 106.2, X1 - 0.3, 125.0), anchors=["SW3"]),
}
# Parts moved out of their schematic section to keep the +5V net short: R16 (top
# of the VBUS-sense divider) sits in the power corner and R17/C15 at the module's ADC pin; the
# amp UVP divider sits by the LED buffer's +5V pin (AMP_UVP runs to U10 as a signal).
# Decoupling capacitors sit at their own supply pin (layout_checklist 7).
PIN_ANCHOR = {"C35": ("U10", "9"), "C9": ("U4", "4"), "C10": ("L1", "2"), "C13": ("U5", "2"),
              "C12": ("U5", "2"), "C18": ("U8", "1"), "C19": ("U8", "5"), "C16": ("U6", "14"),
              "C23": ("U9", "1"), "C25": ("U9", "8"), "C27": ("U9", "20")}
REF_GROUP = {"R16": "vsense", "R35": "uvp", "R36": "uvp",
             # open-drain pull-ups at the module end of their nets, clear of U3's pin escape
             "R9": "esp", "R42": "esp"}
REF_GROUP.update({"D3": "hpjack", "D4": "hpjack", "TP8": "hpjack", "TP9": "hpjack", "TP4": "ledsw"})
GROUPS["hpjack"] = dict(region=(X0 + 0.3, 132.0, 118.8, Y1 - 0.3), anchors=["J3"])
GROUPS["i2c"] = dict(region=(139.0, 106.2, X1 - 0.3, 134.0), anchors=["J4", "U11"])
GROUPS["vsense"] = dict(region=(150.4, 124.0, X1 - 0.3, Y1 - 0.3), anchors=["U4", "U2"])
GROUPS["uvp"] = dict(region=(113.0, 126.3, 138.0, 149.7), anchors=["U6"])
SECTION_GROUP = {
    "USB-C input": "usb", "input eFuse: VBUS -> +5V": "efuse",
    "LED rail switch: +5V -> +5V_LED, OVLO": "ledsw", "3.3 V buck": "buck",
    "ESP32-S3 module": "esp", "LED clock and data to RJ45": "led", "audio": "audio", "knob": "knob",
    "expansion socket": "i2c",
}
POWER = {"GND", "+3V3", "+5V", "+3V3A", "VBUS"}
# No vias among the RJ45 pins: they would cut the thermal spokes of its GND pins.
RJ45_NO_VIA = (137.2, 139.0, 146.8, 144.4)
PASSIVE_GAP = 0.25                       # courtyard inflation while placing: room for vias and tracks


def rect_of(fp, inflate=0.0):
    """Courtyard bounding box in board mm (fab box for the module, whose courtyard holds the keep-out)."""
    layer = pcbnew.F_Fab if fp.GetReference() == "U5" else pcbnew.F_CrtYd
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() == layer:
            b = g.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    for p in fp.Pads():
        b = p.GetBoundingBox()
        xs += [b.GetLeft(), b.GetRight()]; ys += [b.GetTop(), b.GetBottom()]
    T = pcbnew.ToMM
    return (T(min(xs)) - inflate, T(min(ys)) - inflate, T(max(xs)) + inflate, T(max(ys)) + inflate)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Placer:
    def __init__(self, bd, parts):
        self.bd, self.parts, self.occ, self.used = bd, parts, {}, {}

    def put(self, ref, x, y, rot):
        fp = self.bd.place(ref, self.parts[ref], x, y, rot)
        self.occ[ref] = rect_of(fp)
        return fp

    def free(self, r, region, me=None):
        if r[0] < region[0] or r[1] < region[1] or r[2] > region[2] or r[3] > region[3]:
            return False
        if r[0] < X0 + 0.3 or r[1] < Y0 + 0.3 or r[2] > X1 - 0.3 or r[3] > Y1 - 0.3:
            return False
        if overlap(r, KEEPOUT) or any(overlap(r, q) for q in RESERVED):
            return False
        for (hx, hy) in HOLES:
            if overlap(r, (hx - 2.2, hy - 2.2, hx + 2.2, hy + 2.2)):
                return False
        return not any(overlap(r, o) for k, o in self.occ.items() if k != me)

    def passive(self, ref, group):
        g = GROUPS[group]
        part = self.parts[ref]
        nets = list(part["pins"].items())            # [(pin, net)]
        # Pin to attach by: a signal net first, then a power net other than GND.
        order = sorted(nets, key=lambda pn: (pn[1] == "GND", pn[1] in POWER))
        if ref in PIN_ANCHOR:                         # decoupling: this exact supply pin
            aref, anum = PIN_ANCHOR[ref]
            apad = [p for p in self.bd.fps[aref].Pads() if p.GetNumber() == anum][0]
            pin = [pn for pn, net in nets if net == apad.GetNetname()][0]
            return self._place_at(ref, part, group, g, pin, aref, apad)
        anchors = [a for a in g["anchors"] if a in self.bd.fps] + \
                  [r for r in self.used.get(group, []) if r != ref]
        best = None
        for pin, net in order:
            if not net:
                continue
            cands = []
            for a in anchors:
                for p in self.bd.fps[a].Pads():
                    if p.GetNetname() == net and p.GetNumber():
                        cands.append((a, p))
            if cands:
                cands.sort(key=lambda ap: self.used.get(("pad", ap[0], ap[1].GetNumber()), 0))
                best = (pin, cands[0])
                break
        if best is None:
            return False
        pin, (aref, apad) = best
        return self._place_at(ref, part, group, g, pin, aref, apad)

    def _place_at(self, ref, part, group, g, pin, aref, apad):
        self.used[("pad", aref, apad.GetNumber())] = self.used.get(("pad", aref, apad.GetNumber()), 0) + 1
        afp = self.bd.fps[aref]
        ax, ay = pcbnew.ToMM(apad.GetPosition().x), pcbnew.ToMM(apad.GetPosition().y)
        cx, cy = pcbnew.ToMM(afp.GetPosition().x), pcbnew.ToMM(afp.GetPosition().y)
        if aref in self.occ and aref[0] in "UJDLS" and aref not in ("D2",):
            r = self.occ[aref]
            hw, hh = (r[2] - r[0]) / 2, (r[3] - r[1]) / 2
            mx, my = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            dx, dy = (ax - mx) / max(hw, 0.1), (ay - my) / max(hh, 0.1)
            n = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
        else:
            dx, dy = ax - cx, ay - cy
            n = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
        near1 = pin == "1"
        fp = self.bd.place(ref, part, 0, 0, 0)
        sides = [n] + [m for m in ((1, 0), (-1, 0), (0, 1), (0, -1)) if m != n]
        for n in sides:
            rot = {(1, 0): 0 if near1 else 180, (-1, 0): 180 if near1 else 0,
                   (0, 1): 270 if near1 else 90, (0, -1): 90 if near1 else 270}[n]
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pt(0, 0))
            r0 = rect_of(fp)
            hl = (r0[2] - r0[0]) / 2 if n[0] else (r0[3] - r0[1]) / 2
            t = (-n[1], n[0])
            steps = [(k, s) for k in range(0, 16) for s in range(-12, 13)]
            steps.sort(key=lambda ks: ks[0] * 1.2 + abs(ks[1]) * 0.55)
            for k, s in steps:
                d = 0.35 + hl + k * 0.5
                x = ax + n[0] * d + t[0] * s * 0.5
                y = ay + n[1] * d + t[1] * s * 0.5
                x, y = round(x / 0.05) * 0.05, round(y / 0.05) * 0.05
                fp.SetPosition(pt(x, y))
                r = rect_of(fp, PASSIVE_GAP)
                if self.free(r, g["region"], ref):
                    self.occ[ref] = r
                    self.used.setdefault(group, []).append(ref)
                    return True
        self.bd.b.Remove(fp)
        del self.bd.fps[ref]
        return False


def build(place_only=False):
    parts = read_netlist(os.path.join(MAIN, "netlist.csv"))
    sections = {}
    import csv
    for r in csv.DictReader(open(os.path.join(MAIN, "netlist.csv"), newline="")):
        sections[r["ref"]] = r["section"]
    bd = Board(layers=4)
    ds = bd.b.GetDesignSettings()
    ds.m_HoleClearance = mm(0.3)             # same as the project rule, for zone fills
    # 0.65 mm vias: with 0.15 mm clearance their centres stay 0.8 mm apart, so drilled holes
    # keep JLC's 0.5 mm, which Freerouting does not check by itself.
    ds.m_NetSettings.GetDefaultNetclass().SetViaDiameter(mm(VIA_D))
    pl = Placer(bd, parts)
    for ref, (x, y, rot) in FIXED.items():
        pl.put(ref, x, y, rot)
    todo = [r for r in parts if r not in FIXED]
    for _ in range(4):                     # chains attach to passives placed earlier
        left = []
        for ref in todo:
            if not pl.passive(ref, REF_GROUP.get(ref) or SECTION_GROUP[sections[ref]]):
                left.append(ref)
        todo = left
        if not todo:
            break
    if todo and not place_only:
        raise SystemExit(f"could not place: {todo}")
    if todo:
        print("could not place:", todo)
    outline(bd)
    for i, (x, y) in enumerate(HOLES, 1):
        mounting_hole(bd, f"H{i}", x, y)
    os.makedirs(os.path.dirname(DSN), exist_ok=True)
    print("placed", len(bd.fps), "parts")
    if not place_only:
        copper(bd)
        bd.fill_zones()
    bd.save(PCB)
    if not place_only:
        print("dsn export:", pcbnew.ExportSpecctraDSN(bd.b, DSN))
    print("saved", PCB)
    return bd


def outline(bd):
    def seg(a, b):
        s = pcbnew.PCB_SHAPE(bd.b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        bd.b.Add(s)

    def arc(c, start):
        s = pcbnew.PCB_SHAPE(bd.b); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(pt(*c)); s.SetStart(pt(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); bd.b.Add(s)
    r = CORNER_R
    seg((X0 + r, Y0), (X1 - r, Y0)); seg((X1, Y0 + r), (X1, Y1 - r))
    seg((X1 - r, Y1), (X0 + r, Y1)); seg((X0, Y1 - r), (X0, Y0 + r))
    arc((X1 - r, Y0 + r), (X1 - r, Y0)); arc((X1 - r, Y1 - r), (X1, Y1 - r))
    arc((X0 + r, Y1 - r), (X0 + r, Y1)); arc((X0 + r, Y0 + r), (X0, Y0 + r))


def mounting_hole(bd, ref, x, y):
    fp = pcbnew.FootprintLoad(
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/MountingHole.pretty",
        "MountingHole_2.2mm_M2")
    fp.SetReference(ref)
    fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True); fp.SetBoardOnly(True)
    fp.Reference().SetVisible(False)
    bd.b.Add(fp)
    fp.SetPosition(pt(x, y))


# ---------------------------------------------------------------- copper
PLANE_NETS = ("GND", "+3V3")           # In1 = GND, In2 = +3V3
# Router classes (autoroute.py --class): large-pad high-current nets at 0.5 mm; +5V and +3V3A
# at 0.3 mm because they reach 0.65 mm-pitch TSSOP pins. The 0.73 A +5V run from U2 to U3 is
# drawn by script at 0.8 mm (eFuse_link).
ROUTE_CLASSES = ["HICUR=0.5:VBUS,+5V_LED,BUCK_SW", "PWR=0.25:+5V"]
STUB_W = 0.3
VIA_D = 0.65


class Copper:
    """Locked copper drawn by script, with real-geometry clearance checks."""

    def __init__(self, bd):
        self.bd = bd
        self.items = []                      # our tracks and vias

    def _hits(self, item, net, clearance):
        cl = mm(clearance)
        for fp in self.bd.b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() == net and net:
                    continue
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if not (p.IsOnLayer(layer) and item.IsOnLayer(layer)):
                        continue
                    if p.GetEffectiveShape(layer).Collide(item.GetEffectiveShape(layer), cl):
                        self.last_hit = f"{fp.GetReference()} pad {p.GetNumber()} ({p.GetNetname()})"
                        return True
                if p.GetDrillSize().x and item.Type() == pcbnew.PCB_VIA_T:
                    d = (p.GetPosition() - item.GetPosition()).EuclideanNorm()
                    if pcbnew.ToMM(d) < (pcbnew.ToMM(p.GetDrillSize().x) + 0.3) / 2 + 0.5:
                        return True
        for o in self.items:
            if o.Type() == pcbnew.PCB_VIA_T and item.Type() == pcbnew.PCB_VIA_T and \
                    pcbnew.ToMM((o.GetPosition() - item.GetPosition()).EuclideanNorm()) < 0.85:
                return True                   # drilled holes 0.5 mm apart, any net
            if o.GetNetname() == net:
                continue
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if o.IsOnLayer(layer) and item.IsOnLayer(layer) and \
                        o.GetEffectiveShape(layer).Collide(item.GetEffectiveShape(layer), cl):
                    self.last_hit = f"our {o.GetClass()} on {o.GetNetname()} at {pcbnew.ToMM(o.GetPosition().x):.2f},{pcbnew.ToMM(o.GetPosition().y):.2f}"
                    return True
        return False

    def _inside(self, x, y, r):
        if overlap((x - r, y - r, x + r, y + r), KEEPOUT):
            return False
        return X0 + 0.3 + r < x < X1 - 0.3 - r and Y0 + 0.3 + r < y < Y1 - 0.3 - r

    def track(self, a, b, w, net, layer=pcbnew.F_Cu):
        t = self.bd.track(a, b, w, layer, net)
        self.items.append(t)
        return t

    def stub_via(self, pad, prefer):
        """Short track from an SMD pad to a via into the planes. Fails loudly."""
        for w, cl in ((STUB_W, 0.2), (0.2, 0.16)):
            v = self._stub_via(pad, prefer, w, cl)
            if v:
                return v
        ref = pad.GetParentFootprint().GetReference()
        raise SystemExit(f"no room for a plane via at {ref} pad {pad.GetNumber()} ({pad.GetNetname()})")

    def _stub_via(self, pad, prefer, w, cl):
        net = pad.GetNetname()
        px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
        bb = pad.GetBoundingBox()
        hw, hh = pcbnew.ToMM(bb.GetWidth()) / 2, pcbnew.ToMM(bb.GetHeight()) / 2
        dirs = [prefer] + [d for d in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                       (0.707, 0.707), (-0.707, 0.707), (0.707, -0.707), (-0.707, -0.707))
                           if d != prefer]
        # A same-net via close by can be shared.
        for o in sorted((o for o in self.items if o.Type() == pcbnew.PCB_VIA_T and o.GetNetname() == net),
                        key=lambda o: (o.GetPosition() - pad.GetPosition()).EuclideanNorm()):
            if pcbnew.ToMM((o.GetPosition() - pad.GetPosition()).EuclideanNorm()) > 1.8:
                break
            t = pcbnew.PCB_TRACK(self.bd.b)
            t.SetStart(pad.GetPosition()); t.SetEnd(o.GetPosition()); t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu); t.SetNet(self.bd.net(net))
            if not self._hits(t, net, cl):
                t.SetLocked(True); self.bd.b.Add(t); self.items.append(t)
                return pcbnew.ToMM(o.GetPosition().x), pcbnew.ToMM(o.GetPosition().y)
        for reach_extra in (0.5, 0.7, 0.9, 1.2, 1.5, 1.9):
            for dx, dy in dirs:
                reach = abs(dx) * hw + abs(dy) * hh + reach_extra
                v = (round(px + dx * reach, 3), round(py + dy * reach, 3))
                if not self._inside(v[0], v[1], 0.3):
                    continue
                via = pcbnew.PCB_VIA(self.bd.b)
                via.SetPosition(pt(*v)); via.SetWidth(mm(VIA_D)); via.SetDrill(mm(0.3))
                via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNet(self.bd.net(net))
                t = pcbnew.PCB_TRACK(self.bd.b)
                t.SetStart(pt(px, py)); t.SetEnd(pt(*v)); t.SetWidth(mm(w))
                t.SetLayer(pcbnew.F_Cu); t.SetNet(self.bd.net(net))
                if self._hits(via, net, cl) or self._hits(t, net, cl):
                    continue
                via.SetLocked(True); t.SetLocked(True)
                self.bd.b.Add(t); self.bd.b.Add(via)
                self.items += [t, via]
                return v
        return None


def efuse_stubs(cu, bd, ref):
    """Feed the 0.3 mm IN/OUT bars from both ends (checklist 9): 0.3 mm stubs that turn away
    from each other, so the autorouter can join them with 0.5 mm tracks."""
    fp = bd.fps[ref]
    ends = []
    for num, side in (("5", -1), ("6", 1)):
        pad = [p for p in fp.Pads() if p.GetNumber() == num][0]
        net = pad.GetNetname()
        x = pcbnew.ToMM(pad.GetPosition().x)
        cy = pcbnew.ToMM(fp.GetPosition().y)
        for end in (-1, 1):
            a = (x, cy + end * 1.05)              # starts inside the pad: Freerouting needs overlap
            b = (x, cy + end * 1.55)
            c = (x + side * 0.5, cy + end * 2.05)
            cu.track(a, b, STUB_W, net)
            cu.track(b, c, STUB_W, net)
            v = bd.via(c, net, d=VIA_D); cu.items.append(v)
            ends.append(c)
        # Join the two ends on B.Cu under the part, so both ends always carry current.
        cu.track(ends[-2], ends[-1], 0.5, net, pcbnew.B_Cu)


def efuse_link(cu, bd):
    """+5V from U2 OUT to U3 IN on B.Cu, 0.8 mm: from U2's OUT join (bottom via) down, left
    under the board's power corner, and up into U3's IN join from below. It stays clear of
    U2's VBUS join and U3's +5V_LED join, which sit between the two."""
    u2 = bd.fps["U2"].GetPosition(); u3 = bd.fps["U3"].GetPosition()
    x2, y2 = pcbnew.ToMM(u2.x) + 0.75, pcbnew.ToMM(u2.y) + 2.05      # U2 pad-6 join, bottom end
    x3, y3 = pcbnew.ToMM(u3.x) - 0.75, pcbnew.ToMM(u3.y) + 2.05      # U3 pad-5 join, bottom end
    yb = y2 + 1.05
    pts = [(x2, y2), (x2, yb), (x3, yb), (x3, y3)]
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(bd.b)
        t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(0.8)); t.SetLayer(pcbnew.B_Cu)
        t.SetNet(bd.net("+5V"))
        if cu._hits(t, "+5V", 0.2):
            raise SystemExit(f"eFuse link blocked between {a} and {b}")
        t.SetLocked(True); bd.b.Add(t); cu.items.append(t)


def P(ref, num):
    return ("pad", ref, num)


# Short locked paths drawn by script where the eFuse corners are too tight for the router:
# (net, width, layer, points); a point is (x, y) or P(ref, pad).
def prewires(bd):
    u3 = bd.fps["U3"].GetPosition()
    v6 = (pcbnew.ToMM(u3.x) + 0.75, pcbnew.ToMM(u3.y) + 2.05)       # U3 OUT join, bottom via
    j4, j5 = bd.pad_xy("J2", "4"), bd.pad_xy("J2", "5")
    u2 = bd.fps["U2"].GetPosition()
    vin = (pcbnew.ToMM(u2.x) - 0.75, pcbnew.ToMM(u2.y) + 2.05)      # U2 IN join, bottom via
    a4, b4 = bd.pad_xy("J1", "A4"), bd.pad_xy("J1", "B4")            # the two VBUS pad pairs
    vl, vr = (a4[0], a4[1] - 1.0), (b4[0], b4[1] - 1.0)
    sw = bd.pad_xy("U4", "3"); l1 = bd.pad_xy("L1", "1")
    return [
        # VBUS: USB-C to U2 IN, 0.5 mm on F.Cu; the right pad pair joins on B.Cu (0.8 mm).
        ("VBUS", 0.5, pcbnew.F_Cu, [a4, vl, (vin[0], vl[1] - 0.7), vin]),
        ("VBUS", 0.5, pcbnew.F_Cu, [b4, vr]),
        ("VBUS", 0.8, pcbnew.B_Cu, [vl, vr]),
        ("VIA", "VBUS", vl), ("VIA", "VBUS", vr),
        # Buck switch node, U4 pin 3 to L1 pin 1.
        ("BUCK_SW", 0.5, pcbnew.F_Cu, [sw, (sw[0], sw[1] + 0.85), (l1[0], l1[1] - 1.4), l1]),
        # TVS cathode straight to the VBUS pad via: short and wide for ESD.
        ("VBUS", 0.5, pcbnew.F_Cu, [vr, P("D1", "1")]),
        ("EFI_ILM", 0.2, pcbnew.F_Cu, [P("U2", "9"), (164.0, 134.275), P("R5", "1")]),
        ("GND", 0.2, pcbnew.F_Cu, [P("U2", "8"), P("R5", "2")]),
        ("+5V_LED", 0.5, pcbnew.F_Cu, [v6, (v6[0], v6[1] + 1.15), (j4[0] + 1.0, v6[1] + 1.15),
                                       (j4[0], j4[1] - 1.0), j4, j5]),
        # C8 joins that path at its corner above the RJ45: +5V_LED is then drawn entirely by script.
        ("+5V_LED", 0.5, pcbnew.F_Cu, [P("TP5", "1"), (bd.pad_xy("TP5", "1")[0], v6[1] + 1.15)]),
        ("+5V_LED", 0.5, pcbnew.F_Cu, [P("C8", "1"), (j4[0] + 1.0, v6[1] + 1.15)]),
    ]
PREWIRED_PADS = {("U2", "8")}            # joined to R5 pad 2, which gets the plane via


def draw_prewires(cu, bd):
    for pw in prewires(bd):
        if pw[0] == "VIA":
            v = pcbnew.PCB_VIA(bd.b)
            v.SetPosition(pt(*pw[2])); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(0.3))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(bd.net(pw[1]))
            if cu._hits(v, pw[1], 0.16):
                raise SystemExit(f"prewire via {pw[1]} at {pw[2]} blocked by {cu.last_hit}")
            v.SetLocked(True); bd.b.Add(v); cu.items.append(v)
            continue
        net, w, layer, pts = pw
        xy = [bd.pad_xy(p[1], p[2]) if isinstance(p, tuple) and p and p[0] == "pad" else p for p in pts]
        for a, b in zip(xy, xy[1:]):
            t = pcbnew.PCB_TRACK(bd.b)
            t.SetStart(pt(*a)); t.SetEnd(pt(*b)); t.SetWidth(mm(w)); t.SetLayer(layer)
            t.SetNet(bd.net(net))
            if cu._hits(t, net, 0.16):
                raise SystemExit(f"prewire {net} blocked between {a} and {b} by {cu.last_hit}")
            t.SetLocked(True); bd.b.Add(t); cu.items.append(t)


def copper(bd):
    cu = Copper(bd)
    no_via_area(bd, RJ45_NO_VIA)
    # Module thermal vias: the footprint drills 0.2 mm, under JLC's and our 0.3 mm rule.
    for p in bd.fps["U5"].Pads():
        if p.GetNumber() == "41" and p.GetDrillSize().x:
            p.SetDrillSize(pcbnew.VECTOR2I(mm(0.3), mm(0.3)))
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for ref in ("U2", "U3"):
        efuse_stubs(cu, bd, ref)
    efuse_link(cu, bd)
    draw_prewires(cu, bd)
    n = 0
    for ref, fp in sorted(bd.fps.items()):
        fx, fy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        for pad in fp.Pads():
            if pad.GetNetname() not in PLANE_NETS or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            if ref == "U5" and pad.GetNumber() == "41":
                continue                      # thermal vias in the footprint
            if (ref, pad.GetNumber()) in PREWIRED_PADS:
                continue
            px, py = pcbnew.ToMM(pad.GetPosition().x), pcbnew.ToMM(pad.GetPosition().y)
            dx, dy = px - fx, py - fy
            prefer = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
            cu.stub_via(pad, prefer)
            n += 1
    zone(bd, pcbnew.In1_Cu, "GND")
    zone(bd, pcbnew.In2_Cu, "+3V3")
    clean_silk(bd)
    labels(bd)
    print(f"copper: {n} plane vias, eFuse stubs on U2/U3")
    return cu


def no_via_area(bd, r):
    """Rule area without vias (tracks allowed), on every copper layer."""
    z = pcbnew.ZONE(bd.b)
    z.SetIsRuleArea(True)
    z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowTracks(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(False)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
        ol.Append(mm(x), mm(y))
    bd.b.Add(z)


def zone(bd, layer, net, inset=0.4):
    z = pcbnew.ZONE(bd.b)
    z.SetLayer(layer)
    z.SetNet(bd.net(net))
    z.SetLocalClearance(mm(0.3))             # = hole clearance rule
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((X0 + inset, Y0 + inset), (X1 - inset, Y0 + inset),
                 (X1 - inset, Y1 - inset), (X0 + inset, Y1 - inset)):
        ol.Append(mm(x), mm(y))
    bd.b.Add(z)


def clean_silk(bd):
    """Hide references; drop footprint silk that crosses the board edge or lands on another
    part's pads or silk (JLC would clip it anyway). Copper is never touched."""
    bd.hide_silk_refs()
    edge = (X0 + 0.15, Y0 + 0.15, X1 - 0.15, Y1 - 0.15)
    kept, dropped = [], 0
    fps = list(bd.b.GetFootprints())
    for fp in fps:
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() != pcbnew.F_SilkS or g.Type() != pcbnew.PCB_SHAPE_T:
                continue
            b = g.GetBoundingBox()
            r = tuple(pcbnew.ToMM(v) for v in (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
            bad = r[0] < edge[0] or r[1] < edge[1] or r[2] > edge[2] or r[3] > edge[3]
            sh = g.GetEffectiveShape(pcbnew.F_SilkS)
            if not bad:
                for o in fps:
                    if o is fp:
                        continue
                    if any(p.IsOnLayer(pcbnew.F_Cu) and p.GetEffectiveShape(pcbnew.F_Cu).Collide(sh, mm(0.1))
                           for p in o.Pads()):
                        bad = True; break
            if not bad:
                bad = any(k[0] is not fp and k[1].Collide(sh, mm(0.05)) for k in kept)
            if bad:
                fp.Remove(g); dropped += 1
            else:
                kept.append((fp, sh))
    print(f"silk: {dropped} footprint silk items dropped")


LABELS = {"TP1": "TX", "TP2": "RX", "TP3": "GND", "TP4": "5V", "TP5": "5VLED", "TP6": "3V3",
          "TP7": "3V3A", "TP8": "L", "TP9": "R", "J4": "I2C"}


def labels(bd):
    """Silk names for the test pads and the expansion socket, at the nearest free spot."""
    b = bd.b
    boxes = []                               # pads, vias, silk already on the board
    for fp in b.GetFootprints():
        boxes += [p.GetBoundingBox() for p in fp.Pads()]
        boxes += [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]
        f = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab]
        for g in f[1:]:
            f[0].Merge(g)
        boxes += f[:1]                       # nothing under a part body
    boxes += [t.GetBoundingBox() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    missing = []
    for ref, text in LABELS.items():
        fp = bd.fps[ref]
        c = fp.GetPosition()
        t = pcbnew.PCB_TEXT(b)
        t.SetText(text); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.0), mm(1.0))); t.SetTextThickness(mm(0.15))
        spots = [(math.hypot(dx, dy), dx, dy, a) for a in (0, 90)
                 for dx in [k * 0.25 for k in range(-26, 27)] for dy in [k * 0.25 for k in range(-26, 27)]]
        for d, dx, dy, a in sorted(s for s in spots if s[0] <= (6.0 if ref == "J4" else 3.0)):
            t.SetTextAngleDegrees(a)
            t.SetPosition(pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
            r = t.GetBoundingBox(); r.Inflate(mm(0.12))
            q = tuple(pcbnew.ToMM(v) for v in (r.GetLeft(), r.GetTop(), r.GetRight(), r.GetBottom()))
            if q[0] < X0 + 0.4 or q[1] < Y0 + 0.4 or q[2] > X1 - 0.4 or q[3] > Y1 - 0.4:
                continue
            if any(r.Intersects(o) for o in boxes):
                continue
            b.Add(t); boxes.append(t.GetBoundingBox())
            print(f"label {text}: {d:.1f} mm from {ref} at ({pcbnew.ToMM(t.GetPosition().x):.1f}, {pcbnew.ToMM(t.GetPosition().y):.1f})")
            break
        else:
            missing.append(ref)
    # A label far from its pad would point at the wrong part: leave it off (design_spec lists the pads).
    print("no silk label (no free spot close by):", missing)
    if "J4" in missing:
        raise SystemExit("the expansion socket must be labelled: its pinout differs from the eye cable")


def drop_dangling_vias(b):
    """Freerouting sometimes leaves a via joined to one track only (DRC via_dangling).
    Remove router vias (unlocked) of routed nets that touch fewer than two tracks and no pad."""
    ends = {}
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T:
            for p in (t.GetStart(), t.GetEnd()):
                k = (t.GetNetname(), p.x, p.y)
                ends[k] = ends.get(k, 0) + 1
    n = 0
    for v in [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]:
        if v.IsLocked() or v.GetNetname() in PLANE_NETS:
            continue
        p = v.GetPosition()
        on_pad = any(q.GetNetname() == v.GetNetname() and q.HitTest(p)
                     for f in b.GetFootprints() for q in f.Pads())
        if ends.get((v.GetNetname(), p.x, p.y), 0) < 2 and not on_pad:
            b.Delete(v); n += 1
    print(f"removed {n} dangling router via(s)")


def drop_redundant_tracks(b):
    """Freerouting re-draws some locked tracks at the class width on top of them; drop
    unlocked tracks lying on a locked track of the same net and layer, and zero-length ones."""
    locked = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.IsLocked()]

    def on(p, L):
        a, c = L.GetStart(), L.GetEnd()
        ab = c - a; ap = p - a
        n2 = ab.x * ab.x + ab.y * ab.y
        if n2 == 0:
            return (p - a).EuclideanNorm() < 1000
        u = max(0.0, min(1.0, (ap.x * ab.x + ap.y * ab.y) / n2))
        q = pcbnew.VECTOR2I(int(a.x + u * ab.x), int(a.y + u * ab.y))
        return (p - q).EuclideanNorm() < 1000          # 1 um
    n = 0
    for t in [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and not t.IsLocked()]:
        if t.GetLength() == 0 or any(L.GetNetname() == t.GetNetname() and L.GetLayer() == t.GetLayer()
                                     and on(t.GetStart(), L) and on(t.GetEnd(), L) for L in locked):
            b.Delete(t); n += 1
    print(f"removed {n} redundant router track(s)")


def stage2(ses):
    b = pcbnew.LoadBoard(PCB)
    print("ses import:", pcbnew.ImportSpecctraSES(b, ses))
    drop_redundant_tracks(b)
    drop_dangling_vias(b)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(PCB)
    write_project_rules(PCB.replace(".kicad_pcb", ".kicad_pro"))
    print("saved", PCB)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--import-ses":
        stage2(sys.argv[2])
    else:
        build(place_only="--place-only" in sys.argv)
