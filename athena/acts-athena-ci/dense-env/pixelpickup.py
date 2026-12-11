#!/usr/bin/env python3
"""Matched seeds with a CKF candidate: fraction whose candidate picks >= 3 own pixel clusters, by seed purity;
residuals of the own pixel clusters rejected in the inward pass of strip seeds. Reuses ckfdiag.py's parsing.
usage: pixelpickup.py <obs run dir> <legacy dir> <path to ckfdiag.py>
"""
import sys, collections, math
CK = sys.argv.pop(3); src = open(CK).read()
exec(src.split("# chi2 cuts seen in the data")[0])
CUT = 53.4
tab = collections.defaultdict(lambda: [0, 0, 0])  # n, >=3 own pixel picked, found
res = []
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]: own[u].add(g)
    for u, k in targets[evn].items():
        og = own[u]; found = P["trkprob"][k] > 0.5
        for s in e["S"]:
            n = len(s["meas"]); c = sum(1 for g in s["meas"] if g in og)
            if not (c >= 3 and 2 * c >= n) or not s["X"]: continue
            if s["type"] == "SSS":
                sps = [(s["meas"][i] in og, s["meas"][i+1] in og) for i in range(0, n - 1, 2)]
                cls = "pure" if all(a and b for a, b in sps) else "neighbour SP" if any(not a and not b for a, b in sps) else "ghost SP only"
            else:
                cls = "pure" if c == n else "foreign"
            X = [parseX(l) for l in s["X"]]
            npick = len({x["chosen"] for x in X if x["det"] == 0 and x["type"] == "m" and x["chosen"] in og})
            t = tab[(s["type"], cls)]; t[0] += 1; t[1] += npick >= 3
            for x in X:
                if x["det"] == 0 and x["status"] >= 1024 and s["type"] == "SSS":
                    for g, (c2, dx, dy) in x["cands"].items():
                        if g in og and c2 > CUT and x["type"] != "m":
                            res.append((math.hypot(dx, dy), math.hypot(*x["perr"])))
print("matched seeds with a CKF candidate: fraction whose candidate picks >= 3 own pixel clusters, by seed purity")
for (st, cls), (n, ok, _) in sorted(tab.items()):
    print(f"  {st} {cls:16s} n {n:6d}  >=3 own pixel: {100*ok/n:5.1f}%")
import statistics
r = sorted(a for a, b in res); p = sorted(b for a, b in res)
print(f"SSS inward pass, own pixel clusters rejected (chi2 > {CUT}): n {len(res)}, residual median {statistics.median(r):.2f} mm (quartiles {r[len(r)//4]:.2f}-{r[3*len(r)//4]:.2f}), predicted sigma median {statistics.median(p):.3f} mm")
