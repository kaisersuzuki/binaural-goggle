"""Draw a KiCad schematic from a board's netlist.csv.

usage: python3 rev2/tools/gen_schematic.py <board_dir> [name]

Writes <board_dir>/schematic/<name>.kicad_sch (root page with one sheet per
`section` of the CSV) and one sub-sheet per section. Every part is a box
symbol of its own; every pin carries a global label with its net name, and
an empty net gets a no-connect flag. There are no wires, so the drawing can
only say what the CSV says. tools/check_schematic.py exports kicad-cli's own
netlist from it and diffs that against the CSV.

Generated file: edit the CSV generator, never the schematic.
"""
import csv
import math
import os
import re
import sys
import uuid
from collections import OrderedDict

G = 1.27                                   # KiCad schematic grid
P = 2.54                                   # pin pitch
PIN_LEN = 2.54
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) (hide yes))'
PAPERS = [("A4", 297, 210), ("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594)]
MARGIN = 15.0


def uid(*key):
    """Stable UUID, so a regenerate with no CSV change gives the same files."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "rev2-sch/" + "/".join(key)))


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def g(v):
    """Snap to the 1.27 mm grid and format."""
    v = round(v / G) * G
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def text_w(s):
    return len(s) * 1.05                    # rough width of 1.27 mm text


def read(path):
    parts = OrderedDict()
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            p = parts.setdefault(r["ref"], dict(
                value=r["value"], footprint=r["footprint"], lcsc=r["lcsc"], mpn=r["mpn"],
                dnp=r["dnp"], datasheet=r["datasheet"], section=r.get("section") or "board",
                pins=[]))
            p["pins"].append((r["pin"], r["pin_name"], r["net"]))
    return parts


class Sym:
    """Geometry of one part's box symbol (library coordinates, y up)."""

    def __init__(self, ref, part):
        self.ref, self.part = ref, part
        pins = part["pins"]
        if len(pins) == 2:
            left, right = [pins[0]], [pins[1]]
        else:
            h = math.ceil(len(pins) / 2)
            left, right = pins[:h], pins[h:]
        self.left, self.right = left, right
        n = max(len(left), len(right))
        nl = max([text_w(p[1]) for p in left] + [0])
        nr = max([text_w(p[1]) for p in right] + [0])
        self.half_w = max(2 * P, P * math.ceil((nl + nr + 3.0) / (2 * P)))
        self.top = P * math.ceil((n + 1) / 2)
        self.bottom = self.top - P * (n + 1)
        self.pin_xy = {}                        # pin -> (x, y, side) in library coords
        for i, p in enumerate(left):
            self.pin_xy[p[0]] = (-self.half_w - PIN_LEN, self.top - P * (i + 1), "L")
        for i, p in enumerate(right):
            self.pin_xy[p[0]] = (self.half_w + PIN_LEN, self.top - P * (i + 1), "R")
        lab = lambda side: max([text_w(p[2] or "x") + 4.0 for p in side] + [0])
        self.lab_l, self.lab_r = lab(left), lab(right)
        self.width = self.lab_l + 2 * (self.half_w + PIN_LEN) + self.lab_r
        self.height = (self.top - self.bottom) + 5 * P      # room for ref above, value below

    def lib(self):
        r = self.ref
        o = [f'\t\t(symbol {q("rev2sch:" + r)}\n\t\t\t(pin_names (offset 1.016))\n'
             f'\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n'
             f'\t\t\t(property "Reference" {q(re.sub(r"[0-9]+$", "", r))} (at 0 {g(self.top + P)} 0) {FONT})\n'
             f'\t\t\t(property "Value" {q(self.part["value"])} (at 0 {g(self.bottom - P)} 0) {FONT})\n'
             f'\t\t\t(property "Footprint" "" (at 0 0 0) {HIDE})\n'
             f'\t\t\t(property "Datasheet" "" (at 0 0 0) {HIDE})\n'
             f'\t\t\t(symbol {q(r + "_0_1")}\n'
             f'\t\t\t\t(rectangle (start {g(-self.half_w)} {g(self.top)}) (end {g(self.half_w)} {g(self.bottom)})'
             f' (stroke (width 0.254) (type default)) (fill (type background)))\n\t\t\t)\n'
             f'\t\t\t(symbol {q(r + "_1_1")}\n']
        for num, name, _ in self.left + self.right:
            x, y, side = self.pin_xy[num]
            ang = 0 if side == "L" else 180
            o.append(f'\t\t\t\t(pin passive line (at {g(x)} {g(y)} {ang}) (length {g(PIN_LEN)})'
                     f' (name {q(name or "~")} {FONT}) (number {q(num)} {FONT}))\n')
        o.append('\t\t\t)\n\t\t)\n')
        return "".join(o)

    def place(self, X, Y, project, path):
        r, p = self.ref, self.part
        o = [f'\t(symbol (lib_id {q("rev2sch:" + r)}) (at {g(X)} {g(Y)} 0) (unit 1)\n'
             f'\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp {"yes" if p["dnp"] else "no"})\n'
             f'\t\t(uuid {q(uid(r))})\n'
             f'\t\t(property "Reference" {q(r)} (at {g(X)} {g(Y - self.top - P)} 0) {FONT})\n'
             f'\t\t(property "Value" {q(p["value"])} (at {g(X)} {g(Y - self.bottom + P)} 0) {FONT})\n'
             f'\t\t(property "Footprint" {q(p["footprint"])} (at {g(X)} {g(Y)} 0) {HIDE})\n'
             f'\t\t(property "Datasheet" {q(p["datasheet"])} (at {g(X)} {g(Y)} 0) {HIDE})\n'
             f'\t\t(property "LCSC" {q(p["lcsc"])} (at {g(X)} {g(Y)} 0) {HIDE})\n'
             f'\t\t(property "MPN" {q(p["mpn"])} (at {g(X)} {g(Y)} 0) {HIDE})\n']
        for num, _, _ in p["pins"]:
            o.append(f'\t\t(pin {q(num)} (uuid {q(uid(r, "pin", num))}))\n')
        o.append(f'\t\t(instances (project {q(project)} (path {q(path)} (reference {q(r)}) (unit 1))))\n\t)\n')
        for num, _, net in p["pins"]:
            x, y, side = self.pin_xy[num]
            ax, ay = X + x, Y - y
            if net == "":
                o.append(f'\t(no_connect (at {g(ax)} {g(ay)}) (uuid {q(uid(r, "nc", num))}))\n')
                continue
            ang, just = (180, "right") if side == "L" else (0, "left")
            o.append(f'\t(global_label {q(net)} (shape passive) (at {g(ax)} {g(ay)} {ang})'
                     f' (fields_autoplaced yes)\n\t\t(effects (font (size 1.27 1.27)) (justify {just}))'
                     f'\n\t\t(uuid {q(uid(r, "lab", num))})\n'
                     f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {g(ax)} {g(ay)} 0) {HIDE})\n\t)\n')
        return "".join(o)


def layout(syms):
    """Rows left to right; the smallest paper that fits. Returns paper, [(sym, X, Y)]."""
    for paper, W, H in PAPERS:
        x, y, row_h, out = MARGIN, MARGIN + 10, 0.0, []
        ok = True
        for s in syms:
            if x + s.width > W - MARGIN and out:
                x, y, row_h = MARGIN, y + row_h, 0.0
            X = x + s.lab_l + s.half_w + PIN_LEN
            Y = y + P + s.top
            out.append((s, X, Y))
            x += s.width + P
            row_h = max(row_h, s.height)
            if x - P > W - MARGIN or y + row_h > H - MARGIN - 35:   # leave room for the title block
                ok = False
        if ok:
            return paper, out
    raise SystemExit("schematic page too full even on A1: split the section")


def header(paper, title, page_uuid, comment):
    return (f'(kicad_sch\n\t(version 20250114)\n\t(generator "rev2_gen_schematic")\n'
            f'\t(generator_version "9.0")\n\t(uuid {q(page_uuid)})\n\t(paper {q(paper)})\n'
            f'\t(title_block (title {q(title)}) (company "binaural-goggle rev 2")\n'
            f'\t\t(comment 1 {q(comment)}))\n')


def main():
    bdir = os.path.abspath(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else os.path.basename(bdir)
    parts = read(os.path.join(bdir, "netlist.csv"))
    sections = OrderedDict()
    for ref, p in parts.items():
        sections.setdefault(p["section"], []).append(ref)
    out = os.path.join(bdir, "schematic")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):                           # drop pages of renamed sections
        if f.endswith(".kicad_sch"):
            os.remove(os.path.join(out, f))
    note = "Generated from netlist.csv by rev2/tools/gen_schematic.py. Do not edit."
    root_uuid = uid(name, "root")
    root = [header("A4", f"{name} board", root_uuid, note), '\t(lib_symbols)\n']
    for i, (sec, refs) in enumerate(sections.items()):
        slug = re.sub(r"[^a-z0-9]+", "_", sec.lower()).strip("_")
        fname = f"s{i + 1}_{slug}.kicad_sch"
        sheet_uuid = uid(name, "sheet", sec)
        syms = [Sym(r, parts[r]) for r in refs]
        paper, placed = layout(syms)
        page = [header(paper, sec, uid(name, "page", sec), note), "\t(lib_symbols\n"]
        page += [s.lib() for s in syms]
        page.append("\t)\n")
        path = f"/{root_uuid}/{sheet_uuid}"
        page += [s.place(X, Y, name, path) for s, X, Y in placed]
        page.append(")\n")
        open(os.path.join(out, fname), "w").write("".join(page))
        x, y = 20 + (i % 3) * 90, 30 + (i // 3) * 30
        root.append(
            f'\t(sheet (at {g(x)} {g(y)}) (size 76.2 15.24) (exclude_from_sim no) (in_bom yes)'
            f' (on_board yes) (dnp no) (fields_autoplaced yes)\n'
            f'\t\t(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))\n'
            f'\t\t(uuid {q(sheet_uuid)})\n'
            f'\t\t(property "Sheetname" {q(sec)} (at {g(x)} {g(y - 1.27)} 0)'
            f' (effects (font (size 1.27 1.27)) (justify left bottom)))\n'
            f'\t\t(property "Sheetfile" {q(fname)} (at {g(x)} {g(y + 16.51)} 0)'
            f' (effects (font (size 1.27 1.27)) (justify left top)))\n'
            f'\t\t(instances (project {q(name)} (path {q("/" + root_uuid)} (page {q(str(i + 2))}))))\n\t)\n')
        print(f"  {fname}: {len(refs)} parts, {paper}")
    root.append('\t(sheet_instances (path "/" (page "1")))\n)\n')
    open(os.path.join(out, f"{name}.kicad_sch"), "w").write("".join(root))
    print(f"wrote {out}/{name}.kicad_sch, {len(sections)} sheets, {len(parts)} parts")


if __name__ == "__main__":
    main()
