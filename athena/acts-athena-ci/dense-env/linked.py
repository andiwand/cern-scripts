#!/usr/bin/env python3
"""Best track linked to each particle at any truth-match probability, to tell lost particles apart:
a linked track with probability <= 0.5 (built on the particle, foreign hits picked up) vs no linked track.

Same particle selection and order as scan.py (event, index).
usage: linked.py <dir with myAOD.pool.root>  ->  <dir>/linked.npz
"""
import ctypes, os, sys
import numpy as np
import ROOT

ROOT.xAOD.Init().ignore()


def u8(tp, s):
    c = ctypes.c_uint8(0)
    return c.value if tp.summaryValue(c, getattr(ROOT.xAOD, s)) else 0


def main():
    d = sys.argv[1]
    f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))  # keep: the tree needs the open file
    t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
    rows = []
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        ev = t.EventInfo.eventNumber()
        best, nlink = {}, {}
        for tp in t.InDetTrackParticles:
            if not tp.isAvailable["float"]("truthMatchProbability"):
                continue
            p = tp.auxdataConst["float"]("truthMatchProbability")
            tru = ROOT.xAOD.TruthHelpers.getTruthParticle(tp)
            if not tru:
                continue
            j = tru.index()
            nlink[j] = nlink.get(j, 0) + 1
            q = (p, u8(tp, "numberOfPixelHits"), u8(tp, "numberOfSCTHits"),
                 u8(tp, "numberOfPixelSharedHits") + u8(tp, "numberOfSCTSharedHits"),
                 u8(tp, "numberOfPixelHoles") + u8(tp, "numberOfSCTHoles"),
                 u8(tp, "numberOfPixelOutliers") + u8(tp, "numberOfSCTOutliers"))
            if j not in best or q > best[j]:
                best[j] = q
        for p in t.TruthParticles:
            if p.status() != 1 or p.charge() == 0 or p.uid() <= 0 or p.uid() > 200000 or p.pt() < 1000 or abs(p.eta()) >= 4.0:
                continue
            b = best.get(p.index(), (-1.0, 0, 0, 0, 0, 0))
            rows.append((ev, p.index()) + b + (nlink.get(p.index(), 0),))
    names = ["event", "index", "prob", "npix", "nstrip", "nshared", "nholes", "noutl", "nlink"]
    a = np.array(rows, dtype=float)
    np.savez(os.path.join(d, "linked.npz"), **{n: a[:, k] for k, n in enumerate(names)})
    print(d, len(rows), "particles")


if __name__ == "__main__":
    main()
