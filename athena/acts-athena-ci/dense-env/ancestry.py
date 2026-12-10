#!/usr/bin/env python3
"""Ancestry of the selected particles (as scan.py): b-hadron / c-hadron ancestor, long-lived parent
(cτ > 1 cm: K0S, K0L, Λ, Σ±, Ξ, Ω, i.e. not 'primary' in the ATLAS sense), parent pdg; plus the Z′ decay
products per event (zdecay: |pdg| of the first Z′ child, per particle).

usage: ancestry.py <dir with myAOD.pool.root>   ->  <dir>/ancestry.npz, prints the Z′ decay table
"""

import collections
import os
import sys

import numpy as np
import ROOT

ROOT.xAOD.Init().ignore()
LONG = {310, 130, 3122, 3112, 3222, 3312, 3322, 3334}


def flavour(pdg):
    a = abs(pdg)
    q = (a // 1000) % 10 if a > 1000 else (a // 100) % 10
    return 5 if q == 5 else 4 if q == 4 else 0


def main():
    d = sys.argv[1]
    f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))
    t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
    rows, zdec, zev = [], collections.Counter(), {}
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        ev = t.EventInfo.eventNumber()
        for p in t.TruthParticles:
            if p.pdgId() == 32 and p.nChildren() >= 2:
                kids = sorted(abs(p.child(k).pdgId()) for k in range(p.nChildren()) if p.child(k))
                if 32 not in kids:
                    zdec[tuple(kids)] += 1
                    zev[ev] = kids[0]
            if p.status() != 1 or p.charge() == 0 or p.uid() <= 0 or p.uid() > 200000 or p.pt() < 1000 or abs(p.eta()) >= 4.0:
                continue
            par = p.parent(0) if p.nParents() else None
            ppdg = par.pdgId() if par else 0
            b = c = 0
            q, depth = par, 0
            while q and depth < 50:
                fl = flavour(q.pdgId())
                b |= fl == 5
                c |= fl == 4
                q = q.parent(0) if q.nParents() else None
                depth += 1
            rows.append((ev, p.index(), b, c, abs(ppdg) in LONG, ppdg, 0))
    a = np.array(rows, dtype=float)
    a[:, 6] = [zev.get(int(e), 0) for e in a[:, 0]]
    np.savez(os.path.join(d, "ancestry.npz"), event=a[:, 0], index=a[:, 1], banc=a[:, 2], canc=a[:, 3],
             longpar=a[:, 4], parpdg=a[:, 5], zdecay=a[:, 6])
    print("Z' decays:", zdec.most_common(8))


if __name__ == "__main__":
    main()
