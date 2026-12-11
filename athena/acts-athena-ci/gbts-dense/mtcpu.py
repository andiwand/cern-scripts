#!/usr/bin/env python3
"""Per-event time of the seeding and finding algorithms from PerfMonMT in MT jobs (indicative), relative to the first.
usage: mtcpu.py <run dir> <variant>..."""
import re, sys
P = re.compile(r"PerfMonMTSvc\s+INFO Execute\s+(\d+)\s+([0-9.]+)\s+\S+\s+\S+\s+(\S+)\s*$")
A = ["ActsPixelSeedingAlg", "ActsStripSeedingAlg", "ActsTrackFindingAlg", "ActsLargeRadiusTrackFindingAlg", "total"]
print("ms per event (change vs the first variant)")
print(f"{'variant':14s}" + "".join(f"{a.replace('Acts', '').replace('Alg', ''):>26s}" for a in A))
B = None
for v in sys.argv[2:]:
    t = {}
    for line in open(f"{sys.argv[1]}/{v}/log.RAWtoALL", errors="replace"):
        m = P.search(line.rstrip())
        if m:
            t[m[3]] = float(m[2]) / int(m[1])
    t["total"] = sum(x for k, x in t.items() if "." not in k)
    B = B or t
    print(f"{v:14s}" + "".join(f"{t[a]:16.1f} ({100 * (t[a] / B[a] - 1):+5.1f}%)" for a in A))
