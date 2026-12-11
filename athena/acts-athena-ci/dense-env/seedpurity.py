#!/usr/bin/env python3
"""Core particles: matched vs pure seeds; space-point composition of matched strip seeds (own, ghost = one own
cluster, neighbour). Reuses the parsing of ckfdiag.py.
usage: seedpurity.py <obs run dir> <legacy dir> <path to ckfdiag.py>
"""
import sys, collections
CK = sys.argv.pop(3); exec(open(CK).read().split("# chi2 cuts seen in the data")[0])
RANKF = ["stored", "shared-hit cut", "failed selection", "extrapolation", "dropped by branch stopper", "duplicate seed"]
def fate(s):
    if not s["X"] and not s["K"]: return "duplicate seed"
    if not s["K"]: return "dropped by branch stopper"
    st = [parseK(l)["status"] for l in s["K"]]
    return "stored" if 1 in st else "shared-hit cut" if 256 in st else "failed selection" if 128 in st else "extrapolation"
spc = {"found": collections.Counter(), "lost": collections.Counter()}
anypure = {"found": [0, 0], "lost": [0, 0], "gap": [0, 0]}
purefate = collections.Counter()
ncore = 0; npure = 0; nmatch = 0; npure_leg = 0
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]: own[u].add(g)
    for u, k in targets[evn].items():
        ncore += 1
        found = bool(P["trkprob"][k] > 0.5); tag = "found" if found else "lost"
        og = own[u]
        matched = []; pure = []
        for s in e["S"]:
            n = len(s["meas"]); c = sum(1 for g in s["meas"] if g in og)
            if c >= 3 and 2 * c >= n:
                matched.append(s)
                if c == n: pure.append(s)
        nmatch += bool(matched); npure += bool(pure)
        if not matched: continue
        anypure[tag][0] += 1; anypure[tag][1] += bool(pure)
        if not found and legfound[k]:
            anypure["gap"][0] += 1; anypure["gap"][1] += bool(pure)
            if pure:
                purefate[min((fate(s) for s in pure), key=RANKF.index)] += 1
        for s in matched:
            if s["type"] != "SSS" or len(s["meas"]) % 2: continue
            for i in range(0, len(s["meas"]), 2):
                a, b = s["meas"][i] in og, s["meas"][i + 1] in og
                spc[tag]["own SP" if a and b else "ghost SP (one own cluster)" if a or b else "neighbour SP"] += 1
print(f"core {ncore}: matched seed (>=3, >=50%) {100*nmatch/ncore:.1f}%, pure seed (all clusters own) {100*npure/ncore:.1f}%")
for t, (n, p) in anypure.items():
    print(f"  {t}: particles with a matched seed {n}, of them with a pure seed {100*p/max(1,n):.1f}%")
print("gap particles with a pure seed: best fate of their pure seeds", dict(purefate))
for t, v in spc.items():
    tt = sum(v.values()); print(f"{t}: space points of matched SSS seeds ({tt}): " + ", ".join(f"{c} {100*n/tt:.1f}%" for c, n in v.most_common()))
