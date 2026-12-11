#!/usr/bin/env python3
"""One row per variant of a gbts-dense Z' run: core pure / matched pixel seed and track efficiency (gbtsreach.txt,
ckfdiag selection), track efficiency over all particles (pT > 1 GeV, r_prod < 300 mm), fakes, pixel and strip seeds per
event (observer dump) and per-event time of the seeding and finding algorithms (PerfMonMT, MT job: indicative only).
usage: summary.py <run dir> <variant>...
"""
import glob, re, sys
import numpy as np

R, VS = sys.argv[1], sys.argv[2:]
PAT = re.compile(r"PerfMonMTSvc\s+INFO Execute\s+(\d+)\s+([0-9.]+)\s+\S+\s+\S+\s+(\S+)\s*$")
ALGS = ["ActsPixelSeedingAlg", "ActsStripSeedingAlg", "ActsTrackFindingAlg"]


def grab(txt, pat):
    m = re.search(pat, txt)
    return float(m.group(1)) if m else float("nan")


hdr = (f"{'variant':12s} {'pure px':>8s} {'pure px|4L':>10s} {'core eff':>9s} {'all eff':>8s} {'fakes':>6s} "
       f"{'PPP/ev':>7s} {'SSS/ev':>7s}" + "".join(f"{a.replace('Acts', '').replace('Alg', ''):>16s}" for a in ALGS))
print(hdr)
for v in VS:
    d = f"{R}/{v}"
    g = open(f"{d}/gbtsreach.txt").read()
    pure = grab(g, r"\nall\s+\d+\s+([0-9.]+)")
    pure4 = grab(g, r">= 4 layers alone\s+\d+\s+([0-9.]+)")
    core = grab(g, r"\nall\s+\d+\s+[0-9.]+\s+[0-9.]+\s+[0-9.]+\s+([0-9.]+)")
    P = np.load(f"{d}/particles.npz")
    sel = (P["pt"] > 1e3) & (P["prodr"] < 300)
    alleff = 100 * np.mean(P["trkprob"][sel] > 0.5)
    fk = open(f"{d}/fakes.txt").read() if glob.glob(f"{d}/fakes.txt") else ""
    fake = grab(fk, r"= ([0-9.]+)%")
    nev = ppp = sss = 0
    for line in open(f"{d}/ckftruth.txt"):
        c = line[:2]
        if c == "E ":
            nev += 1
        elif c == "S ":
            if line.startswith("S PPP"):
                ppp += 1
            elif line.startswith("S SSS"):
                sss += 1
    t = {}
    for line in open(f"{d}/log.RAWtoALL", errors="replace"):
        m = PAT.search(line.rstrip())
        if m:
            t[m.group(3)] = float(m.group(2)) / max(int(m.group(1)), 1)
    print(f"{v:12s} {pure:8.1f} {pure4:10.1f} {core:9.1f} {alleff:8.2f} {fake:6.2f} {ppp / nev:7.1f} {sss / nev:7.1f}"
          + "".join(f"{t.get(a, float('nan')):13.1f} ms" for a in ALGS))
