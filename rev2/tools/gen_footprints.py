"""Write the drawn rev2 footprints: TI RPW0010A (TPS25947), Sunlord SWPA4020S,
MDD SOD-123FL (SMF5.0A) and Alps EC11E18244A5 (patched copy of KiCad's).

usage: python3 rev2/tools/gen_footprints.py rev2/lib/rev2.pretty
"""
import os, sys

LIB = sys.argv[1]


def f(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def text(prop, val, x, y, layer):
    return (f'\t(property "{prop}" "{val}"\n\t\t(at {f(x)} {f(y)} 0)\n\t\t(layer "{layer}")\n'
            f'\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t)\n')


def line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {w}) (type solid)) (layer "{layer}"))\n')


def rect(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_rect (start {f(x1)} {f(y1)}) (end {f(x2)} {f(y2)}) '
            f'(stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n')


# ---------------------------------------------------------------- RPW0010A
# All numbers from TI RPW0010A (4225183/A 08/2019), TPS25947 datasheet
# SLVSFC9C p73 (land pattern, top view) and p74 (stencil).
MASK = 0.025            # TI: NSMD, opening at most 0.05 mm beyond copper
rpw_desc = (
    "TI RPW0010A VQFN-HR-10, 2 x 2 mm, for TPS25947 (TPS259472ARPWR C3662789, "
    "TPS259470ARPWR C3662799). Land pattern from TI drawing 4225183/A (TPS25947 "
    "datasheet SLVSFC9C p73, top view; p72 is the bottom view, not used): pads 5/6 "
    "0.30 x 2.40 at x -/+0.25; pads 2/3/8/9 0.60 x 0.25 at x -/+0.90, y -/+0.225; "
    "corner pads 1/4/7/10 L-shaped, bar 0.60 x 0.30 centred at y -/+0.70 plus leg "
    "x 0.60-0.85 out to y 1.20. All copper gaps 0.20 mm. Pin 1 top left, pads 1-4 "
    "down the left side, 7-10 up the right (datasheet fig 5-1). Second source: "
    "EasyEDA footprint for C3662789 has the same pad numbers and handedness, pads "
    "2/3/5/6/8/9 within 0.02 mm; its corner bars sit 0.05 mm further out (y 0.60-0.90). "
    "Solder mask 0.025 mm per side (TI: 0.05 max), leaving a 0.15 mm web; JLC "
    "minimum bridge 0.10 mm. Paste per p74: pads 5/6 split into two 0.28 x 1.06 "
    "apertures (82 %), corner pads shrunk 0.0075 mm per side (93 %, measured). "
    "Expected JLC CPL correction 0 deg (EasyEDA pin 1 also top left).")

def rpw():
    o = ['(footprint "TI_RPW0010A_VQFN-HR-10_2x2mm"\n\t(version 20241229)\n'
         '\t(generator "rev2-hand")\n\t(layer "F.Cu")\n'
         f'\t(descr "{rpw_desc}")\n\t(tags "VQFN-HR QFN RPW0010A TPS25947 eFuse")\n'
         '\t(attr smd)\n']
    o.append(text("Reference", "REF**", 0, -2.3, "F.SilkS"))
    o.append(text("Value", "TI_RPW0010A_VQFN-HR-10_2x2mm", 0, 2.3, "F.Fab"))
    # fab body 2 x 2 with pin 1 chamfer
    b = 1.0
    for a, c in [((-b + 0.3, -b), (b, -b)), ((b, -b), (b, b)), ((b, b), (-b, b)),
                 ((-b, b), (-b, -b + 0.3)), ((-b, -b + 0.3), (-b + 0.3, -b))]:
        o.append(line(*a, *c, "F.Fab", 0.1))
    # silk: pin 1 corner bracket outside the copper (copper ends at 1.20)
    s = 1.4
    o.append(line(-s, -s, -s + 0.45, -s, "F.SilkS", 0.12))
    o.append(line(-s, -s, -s, -s + 0.45, "F.SilkS", 0.12))
    o.append(rect(-1.5, -1.5, 1.5, 1.5, "F.CrtYd", 0.05))
    m = f"(solder_mask_margin {MASK})"
    # corner pads: anchor = bar, primitive = whole L (pad 1 frame, relative)
    L1 = [(-0.3, -0.15), (0.05, -0.15), (0.05, -0.5), (0.3, -0.5), (0.3, 0.15), (-0.3, 0.15)]
    for num, sx, sy in [("1", -1, -1), ("4", -1, 1), ("7", 1, 1), ("10", 1, -1)]:
        pts = " ".join(f"(xy {f(-sx * x)} {f(-sy * y)})" for x, y in L1)
        o.append(f'\t(pad "{num}" smd custom (at {f(0.9 * sx)} {f(0.7 * sy)}) (size 0.3 0.3)\n'
                 f'\t\t(layers "F.Cu" "F.Paste" "F.Mask") {m} (solder_paste_margin -0.0075)\n'
                 f'\t\t(options (clearance outline) (anchor rect))\n'
                 f'\t\t(primitives (gr_poly (pts {pts}) (width 0) (fill yes)))\n\t)\n')
    for num, x, y in [("2", -0.9, -0.225), ("3", -0.9, 0.225), ("8", 0.9, 0.225), ("9", 0.9, -0.225)]:
        o.append(f'\t(pad "{num}" smd rect (at {f(x)} {f(y)}) (size 0.6 0.25) '
                 f'(layers "F.Cu" "F.Paste" "F.Mask") {m})\n')
    for num, x in [("5", -0.25), ("6", 0.25)]:
        o.append(f'\t(pad "{num}" smd rect (at {f(x)} 0) (size 0.3 2.4) (layers "F.Cu" "F.Mask") {m})\n')
        for y in (-0.67, 0.67):
            o.append(f'\t(pad "" smd rect (at {f(x)} {f(y)}) (size 0.28 1.06) (layers "F.Paste"))\n')
    o.append(")\n")
    return "".join(o)


# ---------------------------------------------------------------- SWPA4020S
sw_desc = (
    "Sunlord SWPA4020S wire-wound power inductor, 4.0 x 4.0 x 2.0 mm (SWPA4020S2R2MT, "
    "LCSC C83423). Land pattern from the Sunlord SWPA datasheet (revised 2022-06-01, "
    "rev2/datasheets/Sunlord_SWPA4020S_C83423.pdf p2): a = 1.9 gap, b = 1.1 pad width, "
    "c = 3.7 pad length, so pads 1.1 x 3.7 at x -/+1.5. Terminals E = 0.95 wide at the "
    "body ends, D = 3.3 long. EasyEDA's C83423 footprint is larger (1.6 x 3.5 at "
    "-/+1.6). Not polarised. Expected JLC CPL correction 0 deg (EasyEDA pads also on x).")

def swpa():
    o = ['(footprint "L_Sunlord_SWPA4020S"\n\t(version 20241229)\n'
         '\t(generator "rev2-hand")\n\t(layer "F.Cu")\n'
         f'\t(descr "{sw_desc}")\n\t(tags "inductor Sunlord SWPA4020S 4020")\n\t(attr smd)\n']
    o.append(text("Reference", "REF**", 0, -3.2, "F.SilkS"))
    o.append(text("Value", "L_Sunlord_SWPA4020S", 0, 3.2, "F.Fab"))
    o.append(rect(-2.0, -2.0, 2.0, 2.0, "F.Fab", 0.1))
    for y in (-2.1, 2.1):
        o.append(line(-2.1, y, 2.1, y, "F.SilkS", 0.12))
    o.append(rect(-2.3, -2.3, 2.3, 2.3, "F.CrtYd", 0.05))
    for num, x in [("1", -1.5), ("2", 1.5)]:
        o.append(f'\t(pad "{num}" smd rect (at {f(x)} 0) (size 1.1 3.7) (layers "F.Cu" "F.Paste" "F.Mask"))\n')
    o.append(")\n")
    return "".join(o)


# ---------------------------------------------------------------- SOD-123FL (MDD SMF5.0A)
sod_desc = (
    "SOD-123FL per the MDD SMF5.0A datasheet (rev 2025A5, rev2/datasheets/MDD_SMF5.0A_C193402.pdf "
    "p2 suggested pad layout): pads 1.2 x 1.2 mm, centres 3.2 mm apart, 2.0 mm gap, 4.4 mm overall. "
    "KiCad's D_SOD-123F is smaller (1.1 x 1.1 at 2.8 mm); EasyEDA's C193402 footprint matches MDD "
    "(1.2 x 1.2 at 3.27 mm). Pad 1 = cathode (colour band, p1 drawing; KiCad diode convention). "
    "Expected JLC CPL correction 0 deg; check the band in the placement preview.")

def sod123fl():
    o = ['(footprint "D_SOD-123FL_MDD"\n\t(version 20241229)\n'
         '\t(generator "rev2-hand")\n\t(layer "F.Cu")\n'
         f'\t(descr "{sod_desc}")\n\t(tags "SOD-123FL diode TVS SMF5.0A")\n\t(attr smd)\n']
    o.append(text("Reference", "REF**", 0, -2.0, "F.SilkS"))
    o.append(text("Value", "D_SOD-123FL_MDD", 0, 2.0, "F.Fab"))
    o.append(rect(-1.4, -0.9, 1.4, 0.9, "F.Fab", 0.1))
    o.append(line(-0.9, -0.9, -0.9, 0.9, "F.Fab", 0.1))           # cathode band
    o.append(line(-2.45, -1.05, 1.6, -1.05, "F.SilkS", 0.12))
    o.append(line(-2.45, 1.05, 1.6, 1.05, "F.SilkS", 0.12))
    o.append(line(-2.45, -1.05, -2.45, 1.05, "F.SilkS", 0.12))     # cathode side closed
    o.append(rect(-2.7, -1.25, 2.7, 1.25, "F.CrtYd", 0.05))
    for num, x in [("1", -1.6), ("2", 1.6)]:
        o.append(f'\t(pad "{num}" smd rect (at {f(x)} 0) (size 1.2 1.2) (layers "F.Cu" "F.Paste" "F.Mask"))\n')
    o.append(")\n")
    return "".join(o)


# ---------------------------------------------------------------- Alps EC11E18244A5
KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
EC11_SRC = os.path.join(KICAD_FP, "Rotary_Encoder.pretty",
                        "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm.kicad_mod")
ec11_desc = (
    "Alps EC11E18244A5 (LCSC C255515), vertical encoder with push switch. Copy of KiCad's "
    "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm with the mounting slots moved to the Alps "
    "mounting-hole figure for this part (tech.alpsalpine.com product page, viewed from the mounting "
    "side, 2026-11-29): slots 1.5(+0.1) x 2.6(+0.1) mm, 12.5 mm outer to outer, so centres 11.0 mm "
    "apart (KiCad: 11.2) and 7.5 mm from the A-C-B row, 7.0 mm from the D-E row. Slot drill 1.6 x 2.7 "
    "(top of tolerance). Terminal holes Alps 1.0(+0.1): drill 1.05. Terminal pitch 2.5 mm and the "
    "14.5 mm row spacing match KiCad (EasyEDA uses 2.54 mm). Pad names: A, C (common, middle), B; "
    "switch D/E = S1/S2 (no polarity). Handedness checked: viewed from the top with D-E above A-C-B, "
    "A is on the left, as in KiCad; an A/B swap would only reverse the direction in firmware.")

def ec11():
    s = open(EC11_SRC).read()
    reps = [
        ('(footprint "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm"',
         '(footprint "RotaryEncoder_Alps_EC11E18244A5"'),
        ('(property "Value" "RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm"',
         '(property "Value" "RotaryEncoder_Alps_EC11E18244A5"'),
        ('(at 7.5 -3.1)', '(at 7.5 -3)'),
        ('(at 7.5 8.1)', '(at 7.5 8)'),
        ('(drill oval 2.8 1.5)', '(drill oval 2.7 1.6)'),
        ('(drill 1)', '(drill 1.05)'),
    ]
    for a, b in reps:
        if a not in s:
            raise SystemExit(f"EC11 source changed, missing: {a}")
        s = s.replace(a, b)
    import re
    s, n = re.subn(r'\(descr "[^"]*"\)', f'(descr "{ec11_desc}")', s, count=1)
    assert n == 1
    return s


open(os.path.join(LIB, "TI_RPW0010A_VQFN-HR-10_2x2mm.kicad_mod"), "w").write(rpw())
open(os.path.join(LIB, "L_Sunlord_SWPA4020S.kicad_mod"), "w").write(swpa())
open(os.path.join(LIB, "D_SOD-123FL_MDD.kicad_mod"), "w").write(sod123fl())
open(os.path.join(LIB, "RotaryEncoder_Alps_EC11E18244A5.kicad_mod"), "w").write(ec11())
print("written")
