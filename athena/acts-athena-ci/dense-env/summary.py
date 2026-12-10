#!/usr/bin/env python3
"""Tables from the per-particle records of scan.py: efficiency of seeds and final tracks vs local density
(dR to the nearest charged particle) and pT, per variant; particle-by-particle comparison against the first.

usage: summary.py <run dir> <variant>...   ->  prints tables, writes <run dir>/summary.json
"""

import json
import sys

import numpy as np

DR = [0, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, np.inf]
PT = [1, 2, 5, 10, 20, 50, 100, 200, np.inf]


def load(d):
    a = dict(np.load(f"{d}/particles.npz"))
    o = np.lexsort((a["index"], a["event"]))
    return {k: (v[o] if v.ndim and len(v) == len(o) else v) for k, v in a.items()}


def binned(x, edges, m):
    i = np.digitize(x, edges) - 1
    return [(int((i == b).sum()), float(m[i == b].mean()) if (i == b).any() else float("nan")) for b in range(len(edges) - 1)]


def err(p, n):
    return 100 * np.sqrt(max(p * (1 - p), 1e-12) / max(n, 1))


def main():
    rd, vs = sys.argv[1], sys.argv[2:]
    data = {v: load(f"{rd}/{v}") for v in vs}
    ref = data[vs[0]]
    for v in vs[1:]:
        assert np.array_equal(data[v]["event"], ref["event"]) and np.array_equal(data[v]["index"], ref["index"]), v
    out = {"dr_edges": [x if np.isfinite(x) else None for x in DR], "pt_edges": [x if np.isfinite(x) else None for x in PT], "variants": {}}
    n = len(ref["pt"])
    print(f"particles {n}, events {len(np.unique(ref['event']))}")
    sels = {"all": np.ones(n, bool), "prodr<2mm": ref["prodr"] < 2.0}
    for sname, s in sels.items():
        print(f"\n== {sname}: {s.sum()} particles")
        print(f"{'variant':14s} {'track':>14s} {'dup':>6s} {'seed pix':>9s} {'seed strip':>10s} {'seed any':>9s} {'seed, no trk':>12s} {'trk, no seed':>12s}")
        for v in vs:
            a = data[v]
            trk = a["trkprob"][s] > 0.5
            e = trk.mean()
            row = f"{v:14s} {100 * e:7.2f}±{err(e, s.sum()):4.2f} {100 * (a['ntrk'][s] > 1).mean():6.2f}"
            if a["has_seeds"]:
                sp, ss = a["seedpix"][s] > 0, a["seedstrip"][s] > 0
                sa = sp | ss
                row += f" {100 * sp.mean():9.2f} {100 * ss.mean():10.2f} {100 * sa.mean():9.2f} {100 * (sa & ~trk).mean():12.2f} {100 * (~sa & trk).mean():12.2f}"
            print(row)
    s = sels["all"]
    for name, x, edges in (("mindr", ref["mindr"], DR), ("pt", ref["pt"] / 1000, PT)):
        print(f"\n== track efficiency [%] vs {name}, bins {edges}")
        cnt = [c for c, _ in binned(x, edges, np.ones(n))]
        print(f"{'particles':14s} " + " ".join(f"{c:8d}" for c in cnt))
        for v in vs:
            a = data[v]
            rec = {"track": binned(x, edges, a["trkprob"] > 0.5)}
            if a["has_seeds"]:
                rec["seed_pix"] = binned(x, edges, a["seedpix"] > 0)
                rec["seed_strip"] = binned(x, edges, a["seedstrip"] > 0)
                rec["seed_any"] = binned(x, edges, (a["seedpix"] > 0) | (a["seedstrip"] > 0))
            out["variants"].setdefault(v, {})[name] = rec
            for k, r in rec.items():
                print(f"{v + ' ' + k:24s} " + " ".join(f"{100 * e:8.2f}" for _, e in r))
    print(f"\n== paired vs {vs[0]}: particles found only by one side (% of all)")
    t0 = ref["trkprob"] > 0.5
    for v in vs[1:]:
        t1 = data[v]["trkprob"] > 0.5
        print(f"{v:14s} only {vs[0]} {100 * (t0 & ~t1).mean():5.2f}  only {v} {100 * (t1 & ~t0).mean():5.2f}  net {100 * (t1.mean() - t0.mean()):+5.2f}")
    json.dump(out, open(f"{rd}/summary.json", "w"), indent=1)


if __name__ == "__main__":
    main()
