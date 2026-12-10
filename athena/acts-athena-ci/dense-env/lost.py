"""Seeded core particles: found / linked track with prob <= 0.5 / no linked track (needs linked.npz).
usage: lost.py <run>
"""
import numpy as np, sys
R = sys.argv[1]
def load(p):
    a = dict(np.load(p)); o = np.lexsort((a["index"], a["event"])); return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)}
j = load(f"{R}/legacy/jets.npz"); P = load(f"{R}/legacy_full/particles.npz"); T = load(f"{R}/tcs/particles.npz")
core = (P["pt"] > 1e4) & (np.abs(j["jeteta"]) < 1.2) & (j["jetdr"] < 0.02) & (P["prodr"] < 300) & (j["jetpt"] >= 2.5e6)
seeded = (T["seedpix"] > 0) | (T["seedstrip"] > 0)
for v in ["legacy_full", "tcs", "tcs_sh", "tcs_loose", "tcs_loose_sh"]:
    L = load(f"{R}/{v}/linked.npz"); assert (L["index"] == P["index"]).all()
    for name, s in [("core 2.5-5 TeV", core), ("core 2.5-5, ACTS-seeded", core & seeded), ("core 2.5-5, prompt <2mm", core & (P["prodr"] < 2)), ("core 2.5-5, r 60-300", core & (P["prodr"] >= 60))]:
        p = L["prob"][s]; n = s.sum()
        ok = p > 0.5; mixed = (p > 0) & (p <= 0.5); none = p <= 0
        m = s & (L["prob"] > 0) & (L["prob"] <= 0.5)
        print(f"{v:12s} {name:26s} n {n:6d}  found {100*ok.mean():5.1f}  linked p<=0.5 {100*mixed.mean():5.1f}  no linked track {100*none.mean():5.1f}"
              + (f"  | mixed: <p> {L['prob'][m].mean():.2f} pix {L['npix'][m].mean():.1f} strip {L['nstrip'][m].mean():.1f} shared {L['nshared'][m].mean():.1f} holes {L['nholes'][m].mean():.2f} outl {L['noutl'][m].mean():.2f}" if m.any() else ""))
    f = core & (L["prob"] > 0.5)
    print(f"{'':12s} found tracks in core: pix {L['npix'][f].mean():.1f} strip {L['nstrip'][f].mean():.1f} shared {L['nshared'][f].mean():.2f} holes {L['nholes'][f].mean():.2f} outl {L['noutl'][f].mean():.2f}")
