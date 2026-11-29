"""Shared helpers for building rev 2 boards with the KiCad pcbnew API.

Run with KiCad's bundled Python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
"""
import csv
import os
from collections import OrderedDict

import pcbnew

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
REV2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBS = {"rev2": os.path.join(REV2, "lib", "rev2.pretty")}

# JLCPCB multilayer rules with margin. Checked against jlcpcb.com/capabilities/pcb-capabilities
# on 2026-11-29: track/space 0.09 mm, via 0.15/0.25 mm (preferred hole >= 0.2, diameter >= 0.45
# to avoid a surcharge), PTH annular ring 0.15 min / 0.20 recommended, PTH to track 0.28 min /
# 0.35 recommended, via hole to track 0.2, pad hole to hole 0.45, silkscreen text 1.0 mm / line 0.15.
RULES = dict(
    track=0.15, clearance=0.15, via_d=0.6, via_drill=0.3,
    edge_clearance=0.3, hole_to_hole=0.5, silk_clearance=0.0,
)


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def read_netlist(path):
    """Return OrderedDict ref -> {fields..., 'pins': {pin: net}}."""
    parts = OrderedDict()
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            p = parts.setdefault(row["ref"], dict(
                value=row["value"], footprint=row["footprint"], lcsc=row["lcsc"],
                mpn=row["mpn"], dnp=row["dnp"], pins=OrderedDict()))
            if row["pin"] in p["pins"] and p["pins"][row["pin"]] != row["net"]:
                raise ValueError(f"{row['ref']}.{row['pin']} on two nets")
            p["pins"][row["pin"]] = row["net"]
    return parts


def load_fp(fpid):
    lib, name = fpid.split(":")
    path = LIBS.get(lib) or os.path.join(KICAD_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise FileNotFoundError(fpid)
    return fp


class Board:
    def __init__(self, layers=4):
        self.b = pcbnew.CreateEmptyBoard()
        self.b.SetCopperLayerCount(layers)
        self.nets = {}
        ds = self.b.GetDesignSettings()
        ds.m_TrackMinWidth = mm(RULES["track"])
        ds.m_MinClearance = mm(RULES["clearance"])
        ds.m_ViasMinSize = mm(RULES["via_d"])
        ds.m_MinThroughDrill = mm(RULES["via_drill"])
        ds.m_CopperEdgeClearance = mm(RULES["edge_clearance"])
        ds.m_HoleToHoleMin = mm(RULES["hole_to_hole"])
        ds.m_SilkClearance = mm(RULES["silk_clearance"])
        nc = ds.m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(mm(RULES["clearance"]))
        nc.SetTrackWidth(mm(0.2))
        nc.SetViaDiameter(mm(RULES["via_d"]))
        nc.SetViaDrill(mm(RULES["via_drill"]))
        self.fps = {}

    def net(self, name):
        if name not in self.nets:
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    def place(self, ref, part, x, y, rot=0.0, bottom=False):
        fp = load_fp(part["footprint"])
        fp.SetReference(ref)
        fp.SetValue(part["value"])
        if part["lcsc"]:
            fp.SetField("LCSC", part["lcsc"])
            fp.GetField("LCSC").SetVisible(False)
        if part["dnp"]:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        self.b.Add(fp)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        if bottom:
            fp.Flip(pt(x, y), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        pads = {}
        for pad in fp.Pads():
            num = pad.GetNumber()
            if num == "":
                continue
            if num not in part["pins"]:
                raise ValueError(f"{ref} pad {num} not in netlist")
            if part["pins"][num] == "":          # empty net in the CSV = no connect
                pad.SetNetCode(0)
            else:
                pad.SetNet(self.net(part["pins"][num]))
            pads.setdefault(num, []).append(pad)
        missing = set(part["pins"]) - set(pads)
        if missing:
            raise ValueError(f"{ref}: netlist pins {missing} not on footprint")
        self.fps[ref] = fp
        return fp

    def pad_xy(self, ref, num):
        p = [p for p in self.fps[ref].Pads() if p.GetNumber() == num][0]
        v = p.GetPosition()
        return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)

    def track(self, a, b, width, layer, netname):
        t = pcbnew.PCB_TRACK(self.b)
        t.SetStart(pt(*a))
        t.SetEnd(pt(*b))
        t.SetWidth(mm(width))
        t.SetLayer(layer)
        t.SetNet(self.net(netname))
        t.SetLocked(True)
        self.b.Add(t)
        return t

    def via(self, xy, netname, d=None, drill=None):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(pt(*xy))
        v.SetWidth(mm(d or RULES["via_d"]))
        v.SetDrill(mm(drill or RULES["via_drill"]))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net(netname))
        v.SetLocked(True)
        self.b.Add(v)
        return v

    def circle_outline(self, cx, cy, d):
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(pt(cx, cy))
        s.SetEnd(pt(cx + d / 2, cy))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        self.b.Add(s)

    def zone_circle(self, cx, cy, d, layer, netname, n=72, clearance=0.25):
        import math
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.net(netname))
        z.SetLocalClearance(mm(clearance))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ol = z.Outline()
        ol.NewOutline()
        r = d / 2
        for i in range(n):
            a = 2 * math.pi * i / n
            ol.Append(mm(cx + r * math.cos(a)), mm(cy + r * math.sin(a)))
        self.b.Add(z)
        return z

    def fill_zones(self):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())

    def text(self, s, x, y, size=1.0, back=False):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(pt(x, y))
        t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.15))
        if back:
            t.SetMirrored(True)
        self.b.Add(t)
        return t

    def hide_silk_refs(self):
        for fp in self.fps.values():
            fp.Reference().SetVisible(False)

    def save(self, path):
        self.b.Save(path)
        write_project_rules(path.replace(".kicad_pcb", ".kicad_pro"))


def write_project_rules(pro):
    """Put the JLC rules into the .kicad_pro, which is where kicad-cli DRC reads them."""
    import json
    if not os.path.exists(pro):            # new board: start from the eye board's project
        d = json.load(open(os.path.join(REV2, "eye", "eye.kicad_pro")))
        d["meta"]["filename"] = os.path.basename(pro)
        json.dump(d, open(pro, "w"), indent=2)
    d = json.load(open(pro))
    r = d["board"]["design_settings"]["rules"]
    r.update(
        min_clearance=RULES["clearance"],
        min_track_width=RULES["track"],
        min_copper_edge_clearance=RULES["edge_clearance"],
        min_hole_to_hole=RULES["hole_to_hole"],
        min_hole_clearance=0.3,
        min_via_diameter=0.45,
        min_via_annular_width=0.15,
        min_through_hole_diameter=0.3,
        min_text_height=1.0,
        min_text_thickness=0.15,
    )
    for c in d["net_settings"]["classes"]:
        if c["name"] == "Default":
            c.update(clearance=RULES["clearance"], track_width=0.2,
                     via_diameter=RULES["via_d"], via_drill=RULES["via_drill"])
    json.dump(d, open(pro, "w"), indent=2)
