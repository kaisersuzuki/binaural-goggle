"""Summarise a kicad-cli DRC JSON report. Exit 1 on any error or unconnected item.

usage: python3 drc_summary.py drc.json [--show N]
"""
import collections
import json
import sys

d = json.load(open(sys.argv[1]))
show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 5
v = d["violations"]
u = d["unconnected_items"]
errs = [x for x in v if x["severity"] == "error"]
print(f"errors {len(errs)}  warnings {len(v) - len(errs)}  unconnected {len(u)}")
for (t, s), n in collections.Counter((x["type"], x["severity"]) for x in v).most_common():
    print(f"  {n:4d} {s:8s} {t}")
seen = collections.Counter()
for x in errs + [dict(type="unconnected", **y) for y in u]:
    seen[x["type"]] += 1
    if seen[x["type"]] <= show:
        items = "; ".join(f"{i['description'][:55]} @({i['pos']['x']:.2f},{i['pos']['y']:.2f})"
                          for i in x["items"])
        print(f"  - {x['type']}: {items}")
sys.exit(1 if errs or u else 0)
