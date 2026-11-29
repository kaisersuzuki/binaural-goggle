"""Third cross-check: the generated schematic against netlist.csv.

usage: python3 rev2/tools/check_schematic.py <board_dir> [name]

Exports kicad-cli's own netlist from <board_dir>/schematic/<name>.kicad_sch
(a separate code path from gen_schematic.py) and compares, for every pin,
its net, plus each part's value, footprint and DNP flag. A no-connect pin
must come out as an "unconnected-..." net and an empty net in the CSV.
Also writes <board_dir>/schematic/<name>.pdf. Exit 1 on any difference.
"""
import csv
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def cli(*args):
    r = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kicad-cli {' '.join(args)} failed:\n{r.stderr}")


def main():
    bdir = os.path.abspath(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else os.path.basename(bdir)
    sch = os.path.join(bdir, "schematic", name + ".kicad_sch")
    with tempfile.TemporaryDirectory() as t:
        xml = os.path.join(t, "n.xml")
        cli("sch", "export", "netlist", "--format", "kicadxml", "-o", xml, sch)
        root = ET.parse(xml).getroot()
        # ERC catches what the netlist cannot: a pin left open without a no-connect
        # flag looks the same as a flagged one in the export. The library-table
        # warnings are expected (the symbols live in the schematic, no tables).
        erc = os.path.join(t, "erc.json")
        cli("sch", "erc", "--format", "json", "--severity-all", "-o", erc, sch)
        import json
        erc_bad = [(v["type"], v["description"], [i["description"] for i in v["items"]])
                   for s in json.load(open(erc))["sheets"] for v in s["violations"]
                   if v["type"] not in ("lib_symbol_issues", "footprint_link_issues")]
    cli("sch", "export", "pdf", "-o", os.path.join(bdir, "schematic", name + ".pdf"), sch)

    got_net, comps = {}, {}
    for c in root.iter("comp"):
        f = {x.get("name"): (x.text or "") for x in c.iter("field")}
        dnp = any(p.get("name") == "dnp" for p in c.iter("property"))
        comps[c.get("ref")] = dict(value=c.findtext("value") or "",
                                   footprint=c.findtext("footprint") or "", dnp=dnp,
                                   lcsc=f.get("LCSC", ""))
    for n in root.iter("net"):
        net = n.get("name")
        if net.startswith("unconnected-("):
            net = ""
        elif net.startswith("/"):
            net = net[1:]
        for node in n.iter("node"):
            key = (node.get("ref"), node.get("pin"))
            if key in got_net:
                print(f"pin on two nets: {key}"); got_net[key] = None
            else:
                got_net[key] = net

    bad = 0
    want_parts = {}
    with open(os.path.join(bdir, "netlist.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        key = (r["ref"], r["pin"])
        want_parts[r["ref"]] = r
        g = got_net.pop(key, "MISSING")
        if g != r["net"]:
            print(f"net {key[0]}.{key[1]}: csv {r['net']!r} schematic {g!r}"); bad += 1
    for key, g in got_net.items():
        print(f"extra pin in schematic: {key[0]}.{key[1]} on {g!r}"); bad += 1
    for ref, r in want_parts.items():
        c = comps.pop(ref, None)
        if c is None:
            print(f"part missing from schematic: {ref}"); bad += 1; continue
        for k, want in (("value", r["value"]), ("footprint", r["footprint"]),
                        ("lcsc", r["lcsc"]), ("dnp", bool(r["dnp"]))):
            if c[k] != want:
                print(f"{ref} {k}: csv {want!r} schematic {c[k]!r}"); bad += 1
    for ref in comps:
        print(f"extra part in schematic: {ref}"); bad += 1
    for t, d, items in erc_bad:
        print(f"ERC {t}: {d} {items}"); bad += 1
    print(f"schematic vs csv: {len(rows)} pins, {len(want_parts)} parts, {bad} differences")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
