#!/usr/bin/env python3
"""Per-particle record of one reco variant: kinematics, local density, matched seeds, final tracks.

Particles: status 1, charged, pT > 1 GeV, |eta| < 4, 0 < uid <= 200000 (generator particles).
Density: dR to the nearest other charged generator particle with pT > 0.5 GeV, and the number of
such particles within dR < 0.02.
Seed matched: >= 3 hits and >= 50% of the seed's hits (clusters) from the particle, from the seed
track particles' truthMatchProbability and hit counts (pixel and strip seeds separately).
Track matched: truthMatchProbability > 0.5 (as common/pairedeff.py).

usage: scan.py <dir with myAOD.pool.root>   ->  <dir>/particles.npz
"""

import ctypes
import os
import sys

import numpy as np
import ROOT

ROOT.xAOD.Init().ignore()
SEEDS = {"pix": "SiSPSeedSegmentsActsPixelTrackParticles", "strip": "SiSPSeedSegmentsActsStripTrackParticles"}


def u8(tp, s):
    c = ctypes.c_uint8(0)
    return c.value if tp.summaryValue(c, getattr(ROOT.xAOD, s)) else 0


def prob(tp):
    return tp.auxdataConst["float"]("truthMatchProbability") if tp.isAvailable["float"]("truthMatchProbability") else -1.0


def main():
    d = sys.argv[1]
    f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))
    t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
    have = {k: bool(t.GetBranch(v)) for k, v in SEEDS.items()}
    rows = []
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        ev = t.EventInfo.eventNumber()
        seed = {k: {} for k in SEEDS}  # particle index -> number of matched seeds
        for k, cn in SEEDS.items():
            if not have[k]:
                continue
            for tp in getattr(t, cn):
                p = prob(tp)
                n = u8(tp, "numberOfPixelHits") + u8(tp, "numberOfSCTHits")
                tru = ROOT.xAOD.TruthHelpers.getTruthParticle(tp)
                if tru and p >= 0.5 and round(p * n) >= 3:
                    seed[k][tru.index()] = seed[k].get(tru.index(), 0) + 1
        best, ntrk = {}, {}
        for tp in t.InDetTrackParticles:
            p = prob(tp)
            tru = ROOT.xAOD.TruthHelpers.getTruthParticle(tp)
            if tru and p > 0.5:
                j = tru.index()
                ntrk[j] = ntrk.get(j, 0) + 1
                q = (p, u8(tp, "numberOfPixelHits") + u8(tp, "numberOfSCTHits"), u8(tp, "numberOfPixelSharedHits") + u8(tp, "numberOfSCTSharedHits"))
                if j not in best or q > best[j]:
                    best[j] = q
        # neighbours: charged generator particles, pT > 0.5 GeV
        nb, sel = [], []
        for p in t.TruthParticles:
            if p.status() != 1 or p.charge() == 0 or p.uid() <= 0 or p.uid() > 200000 or p.pt() < 500:
                continue
            nb.append((p.eta(), p.phi()))
            if p.pt() >= 1000 and abs(p.eta()) < 4.0:
                v = p.prodVtx()
                r = v.perp() if v else 0.0
                sel.append((len(nb) - 1, p.index(), p.pt(), p.eta(), p.phi(), r))
        nb = np.array(nb) if nb else np.zeros((0, 2))
        for k, j, pt, eta, phi, r in sel:
            dphi = np.abs(nb[:, 1] - phi)
            dphi = np.minimum(dphi, 2 * np.pi - dphi)
            dr = np.hypot(nb[:, 0] - eta, dphi)
            dr[k] = np.inf
            b = best.get(j)
            rows.append((ev, j, pt, eta, r, dr.min() if len(dr) > 1 else np.inf, int((dr < 0.02).sum()),
                         seed["pix"].get(j, 0), seed["strip"].get(j, 0), b[0] if b else -1.0, b[1] if b else 0,
                         b[2] if b else 0, ntrk.get(j, 0)))
    names = ["event", "index", "pt", "eta", "prodr", "mindr", "n002", "seedpix", "seedstrip", "trkprob", "trkhits",
             "trkshared", "ntrk"]
    a = np.array(rows, dtype=float)
    np.savez(os.path.join(d, "particles.npz"), **{n: a[:, i] for i, n in enumerate(names)},
             has_seeds=np.array(have["pix"]))
    print(d, len(rows), "particles")


if __name__ == "__main__":
    main()
