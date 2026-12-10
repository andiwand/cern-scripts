#!/usr/bin/env python3
"""Efficiency vs truth-jet pT as in IDTR-2023-01 (Fig. "efficiency of track reconstruction" in jets):
particles pT > 10 GeV, production radius < 300 mm (IDPVM), in jets with |eta| < 1.2, either dR(jet, particle) < 0.02 (core) or < 0.4 (all in jet).
Tracks, seeds (any / pixel / strip) and duplicates per variant. Inputs: <variant>/particles.npz (scan.py)
and <truth variant>/jets.npz (jets.py), joined on (event, index).

usage: jetbins.py <run dir> <truth variant> <variant>...   ->  <run dir>/jetbins.json
"""

import json
import sys

import numpy as np

EDGES = list(range(0, 5001, 250))


def load(path):
    a = dict(np.load(path))
    o = np.lexsort((a["index"], a["event"]))
    return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)} | {k: v for k, v in a.items() if not v.ndim}


def main():
    rd, tv, vs = sys.argv[1], sys.argv[2], sys.argv[3:]
    j = load(f"{rd}/{tv}/jets.npz")
    out = {"edges": EDGES, "selections": {}}
    data = {}
    for v in vs:
        p = load(f"{rd}/{v}/particles.npz")
        assert np.array_equal(p["event"], j["event"]) and np.array_equal(p["index"], j["index"]), v
        data[v] = p
    p0 = data[vs[0]]
    base = (p0["pt"] > 10000) & (np.abs(j["jeteta"]) < 1.2) & (p0["prodr"] < 300)  # IDPVM maxProdVertRadius
    jb = np.digitize(j["jetpt"] / 1000, EDGES) - 1
    for sname, sel in (("core", base & (j["jetdr"] < 0.02)), ("jet", base & (j["jetdr"] < 0.4))):
        rec = {"n": [int((sel & (jb == b)).sum()) for b in range(len(EDGES) - 1)], "variants": {}}
        for v in vs:
            p = data[v]
            m = {"track": p["trkprob"] > 0.5, "dup": p["ntrk"] > 1}
            if p["has_seeds"]:
                m |= {"seed_any": (p["seedpix"] > 0) | (p["seedstrip"] > 0), "seed_pix": p["seedpix"] > 0,
                      "seed_strip": p["seedstrip"] > 0}
            r = {}
            for k, x in m.items():
                r[k] = [float(x[sel & (jb == b)].mean()) if (sel & (jb == b)).any() else None for b in range(len(EDGES) - 1)]
                r[k + "_all"] = float(x[sel].mean())
            rec["variants"][v] = r
        rec["n_all"] = int(sel.sum())
        out["selections"][sname] = rec
        print(sname, rec["n_all"], {v: round(100 * rec["variants"][v]["track_all"], 2) for v in vs})
    json.dump(out, open(f"{rd}/jetbins.json", "w"))


if __name__ == "__main__":
    main()
