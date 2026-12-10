#!/usr/bin/env python3
"""Truth anti-kt R = 0.4 jets and the nearest jet of every selected particle.

Jet inputs: status 1 generator particles (0 < uid <= 200000), neutrinos excluded; jets pT > 20 GeV.
Particles as in scan.py (status 1, charged, pT > 1 GeV, |eta| < 4, generator). Per particle: pT, eta and
dR to the axis of the nearest jet. The truth record is the same in every variant, so one AOD suffices.

usage: jets.py <dir with myAOD.pool.root>   ->  <dir>/jets.npz
"""

import os
import sys

import numpy as np
import ROOT

ROOT.gSystem.Load("libfastjet")
ROOT.gInterpreter.Declare("#include <fastjet/ClusterSequence.hh>")
ROOT.gInterpreter.Declare("""
std::vector<std::array<double, 3>> antikt4(const std::vector<double>& px, const std::vector<double>& py,
                                           const std::vector<double>& pz, const std::vector<double>& e) {
  std::vector<fastjet::PseudoJet> in;
  for (size_t i = 0; i < px.size(); ++i) in.emplace_back(px[i], py[i], pz[i], e[i]);
  fastjet::ClusterSequence cs(in, fastjet::JetDefinition(fastjet::antikt_algorithm, 0.4));
  std::vector<std::array<double, 3>> out;
  for (const auto& j : fastjet::sorted_by_pt(cs.inclusive_jets(20000.))) out.push_back({j.pt(), j.eta(), j.phi_std()});
  return out;
}
""")
ROOT.xAOD.Init().ignore()


def main():
    d = sys.argv[1]
    f = ROOT.TFile.Open(os.path.join(d, "myAOD.pool.root"))
    t = ROOT.xAOD.MakeTransientTree(f, "CollectionTree")
    rows = []
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        ev = t.EventInfo.eventNumber()
        px, py, pz, e = (ROOT.std.vector("double")() for _ in range(4))
        sel = []
        for p in t.TruthParticles:
            if p.status() != 1 or p.uid() <= 0 or p.uid() > 200000:
                continue
            if abs(p.pdgId()) not in (12, 14, 16):
                px.push_back(p.px()), py.push_back(p.py()), pz.push_back(p.pz()), e.push_back(p.e())
            if p.charge() != 0 and p.pt() >= 1000 and abs(p.eta()) < 4.0:
                sel.append((p.index(), p.pt(), p.eta(), p.phi()))
        jets = np.array([[j[0], j[1], j[2]] for j in ROOT.antikt4(px, py, pz, e)]).reshape(-1, 3)
        for j, pt, eta, phi in sel:
            if len(jets):
                dphi = np.abs(jets[:, 2] - phi)
                dphi = np.minimum(dphi, 2 * np.pi - dphi)
                dr = np.hypot(jets[:, 1] - eta, dphi)
                k = int(np.argmin(dr))
                rows.append((ev, j, jets[k, 0], jets[k, 1], dr[k]))
            else:
                rows.append((ev, j, 0.0, 99.0, 99.0))
    a = np.array(rows, dtype=float)
    np.savez(os.path.join(d, "jets.npz"), event=a[:, 0], index=a[:, 1], jetpt=a[:, 2], jeteta=a[:, 3], jetdr=a[:, 4])
    print(d, len(rows), "particles")


if __name__ == "__main__":
    main()
