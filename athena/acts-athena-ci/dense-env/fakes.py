#!/usr/bin/env python3
"""Track counts of one reco variant: all tracks and tracks with truthMatchProbability <= 0.5 (fake).
usage: fakes.py <dir with myAOD.pool.root>
"""
import os, sys
import ROOT

ROOT.xAOD.Init().ignore()
d = sys.argv[1]
f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))
t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
n = nf = 0
for i in range(t.GetEntries()):
    t.GetEntry(i)
    for tp in t.InDetTrackParticles:
        p = tp.auxdataConst["float"]("truthMatchProbability") if tp.isAvailable["float"]("truthMatchProbability") else -1
        n += 1
        nf += p <= 0.5
print(f"{os.path.basename(d)} tracks {n} fake(prob<=0.5) {nf} = {100*nf/n:.2f}% per event {n/t.GetEntries():.1f}")
