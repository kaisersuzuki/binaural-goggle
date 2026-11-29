"""Autoroute signal nets with Freerouting.

usage: python3 autoroute.py board.dsn out.ses [PLANE_NET ...]

The DSN from KiCad is patched first:
- inner layers become "power" layers, so Freerouting never routes signals on the planes;
- plane nets (default GND, +5V) are removed from the routing problem: every
  power connection is already drawn and locked by the build script, and the
  planes join them. Their fixed wires and vias stay as obstacles.
"""
import re
import subprocess
import sys

JAR = "/Users/kaisersuzuki/.local/share/freerouting/freerouting-2.5.0.jar"


def patch(dsn, plane_nets):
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
    out = dsn.replace(".dsn", ".route.dsn")
    open(out, "w").write(s)
    return out


def main():
    dsn, ses = sys.argv[1], sys.argv[2]
    nets = sys.argv[3:] or ["GND", "+5V"]
    routed = patch(dsn, nets)
    r = subprocess.run(["java", "-jar", JAR, "-de", routed, "-do", ses, "-mp", "40",
                        "--gui.enabled=false"], capture_output=True, text=True)
    log = r.stdout + r.stderr
    open(ses.replace(".ses", ".freerouting.log"), "w").write(log)
    m = re.findall(r"Auto-routing stage completed.*?\((\d+) unrouted and (\d+) violations\)", log)
    if r.returncode or not m:
        print(log[-3000:])
        sys.exit(f"freerouting failed (exit {r.returncode})")
    unrouted, viol = map(int, m[-1])
    print(f"freerouting: {unrouted} unrouted, {viol} violations "
          "(violations between no-net fixed power items are expected; KiCad DRC is the gate)")
    sys.exit(1 if unrouted else 0)


if __name__ == "__main__":
    main()
