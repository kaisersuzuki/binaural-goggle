"""Autoroute signal nets with Freerouting.

usage: python3 autoroute.py board.dsn out.ses [PLANE_NET ...] [--class NAME=WIDTH_MM:NET,NET ...]

The DSN from KiCad is patched first:
- inner layers become "power" layers, so Freerouting never routes signals on the planes;
- plane nets (default GND, +5V), and any net drawn entirely by the build script,
  are removed from the routing problem: every connection is already drawn and
  locked (or joined by a plane). Their fixed wires and vias stay as obstacles.
"""
import os
import re
import subprocess
import sys

JAR = "/Users/kaisersuzuki/.local/share/freerouting/freerouting-2.5.0.jar"
ATTEMPTS = 3


def patch(dsn, plane_nets, classes=()):
    s = open(dsn).read()
    s = re.sub(r"\(layer (In\d+\.Cu)\s*\(type signal\)",
               lambda m: f"(layer {m.group(1)}\n      (type power)", s)
    for n in plane_nets:
        q = re.escape(n)
        # Drop the net from the network section.
        s = re.sub(r"\n\s*\(net " + q + r"\s*\n\s*\(pins[^)]*\)\s*\n\s*\)", "", s)
        # Drop it from net-class member lists.
        s = re.sub(r"(\(class [^\n(]*?)\s" + q + r"(?=[\s)])", r"\1", s)
        # Keep fixed wires, vias and planes as no-net obstacles.
        s = s.replace(f"(net {n})", "")
        s = re.sub(r"\(plane " + q + r" ", "(plane __" + n.replace("+", "P") + " ", s)
    # Extra net classes (wider power tracks): move the nets out of the default class.
    for name, width, nets in classes:
        for n in nets:
            s = re.sub(r"(\(class [^\n(]*?)\s" + re.escape(n) + r"(?=[\s)])", r"\1", s)
        via = re.search(r'\(use_via "[^"]+"\)', s).group(0)
        block = (f"(class {name} {' '.join(nets)}\n      (circuit\n        {via}\n      )\n"
                 f"      (rule\n        (width {round(width * 1000)})\n        (clearance 150)\n      )\n    )\n    ")
        s = s.replace("(class kicad_default", block + "(class kicad_default", 1)
    out = dsn.replace(".dsn", ".route.dsn")
    open(out, "w").write(s)
    return out


def main():
    dsn, ses = sys.argv[1], sys.argv[2]
    args, classes, nets = sys.argv[3:], [], []
    while args:
        a = args.pop(0)
        if a == "--class":
            name, rest = args.pop(0).split("=")
            w, members = rest.split(":")
            classes.append((name, float(w), members.split(",")))
        else:
            nets.append(a)
    routed = patch(dsn, nets or ["GND", "+5V"], classes)
    # Freerouting is not deterministic: try up to ATTEMPTS times and keep the best session.
    best = None
    for attempt in range(1, ATTEMPTS + 1):
        unrouted, viol = run_once(routed, f"{ses}.try{attempt}", ses)
        print(f"  attempt {attempt}: {unrouted} unrouted")
        if best is None or unrouted < best[0]:
            best = (unrouted, viol, attempt)
        if unrouted == 0:
            break
    unrouted, viol, attempt = best
    os.replace(f"{ses}.try{attempt}", ses)
    for k in range(1, ATTEMPTS + 1):
        if os.path.exists(f"{ses}.try{k}"):
            os.remove(f"{ses}.try{k}")
    print(f"freerouting: {unrouted} unrouted, {viol} violations (attempt {attempt}; violations between "
          "no-net fixed power items are expected; KiCad DRC is the gate)")
    sys.exit(3 if unrouted else 0)               # 3: open connections, the KiCad DRC gate decides


def run_once(routed, out, ses):
    # No automatic neck-down: it narrows tracks to 0.12 mm at pads, under JLC's 0.15 mm.
    r = subprocess.run(["java", "-jar", JAR, "-de", routed, "-do", out, "-mp", "40",
                        "--gui.enabled=false", "--router.automatic_neckdown=false"],
                       capture_output=True, text=True)
    log = r.stdout + r.stderr
    open(ses.replace(".ses", ".freerouting.log"), "w").write(log)
    m = re.findall(r"Auto-routing stage completed.*?\((\d+) unrouted and (\d+) violations\)", log)
    if r.returncode or not m:
        print(log[-3000:])
        sys.exit(f"freerouting failed (exit {r.returncode})")
    return tuple(map(int, m[-1]))

if __name__ == "__main__":
    main()
