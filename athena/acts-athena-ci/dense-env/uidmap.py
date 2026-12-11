#!/usr/bin/env python3
"""(event, truth index, uid) of the scan.py particle selection, to join the observer dump (uids) with particles.npz.
usage: uidmap.py <dir with myAOD.pool.root>  ->  <dir>/uidmap.npz
"""
import os, sys
import numpy as np
import ROOT

ROOT.xAOD.Init().ignore()
d = sys.argv[1]
f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))
t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
rows = []
for i in range(t.GetEntries()):
    t.GetEntry(i)
    ev = t.EventInfo.eventNumber()
    for p in t.TruthParticles:
        if p.status() == 1 and p.charge() != 0 and 0 < p.uid() <= 200000 and p.pt() >= 1000 and abs(p.eta()) < 4.0:
            rows.append((ev, p.index(), p.uid()))
a = np.array(rows, dtype=np.int64)
np.savez(os.path.join(d, "uidmap.npz"), event=a[:, 0], index=a[:, 1], uid=a[:, 2])
print(d, len(a))
