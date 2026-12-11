#!/usr/bin/env python3
"""Serial CPU of cycle.sh runs, per algorithm, paired per cycle against the first variant (mean +- error of the mean).
usage: cpu.py <cpu dir> <variant>..."""
import glob, re, statistics as st, sys
P = re.compile(r"PerfMonMTSvc\s+INFO Execute\s+(\d+)\s+([0-9.]+)\s+\S+\s+\S+\s+(\S+)\s*$")
A = ["ActsPixelSeedingAlg", "ActsStripSeedingAlg", "ActsTrackFindingAlg", "ActsLargeRadiusTrackFindingAlg", "TOTAL"]


def rd(f):
    t = {m[3]: float(m[2]) for m in (P.search(l.rstrip()) for l in open(f, errors="replace")) if m}
    t["TOTAL"] = sum(v for k, v in t.items() if "." not in k)
    return t


base, vs = sys.argv[1], sys.argv[2:]
C = sorted(glob.glob(f"{base}/c*"))
R = {v: [rd(f"{c}/{v}/log.RAWtoALL") for c in C] for v in vs}
print(f"{len(C)} cycles, serial, ms per job (25 events); change vs {vs[0]} paired per cycle")
print(f"{'algorithm':32s}" + "".join(f"{v:>28s}" for v in vs))
for a in A:
    row = f"{a:32s}"
    for v in vs:
        d = [100 * (x[a] / b[a] - 1) for x, b in zip(R[v], R[vs[0]])]
        row += f"{st.mean(x[a] for x in R[v]):10.0f} {st.mean(d):+6.2f}% ±{st.stdev(d) / len(d) ** .5:4.2f}"
    print(row)
