"""Core particles found only with loose selection + shared hits <= 10: which default cut their tracks fail.
usage: rec.py <run>
"""
import numpy as np, sys
R = sys.argv[1]
def load(p):
    a = dict(np.load(p)); o = np.lexsort((a["index"], a["event"])); return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)}
j = load(f"{R}/legacy/jets.npz"); P = load(f"{R}/legacy_full/particles.npz")
T = load(f"{R}/tcs/particles.npz"); S = load(f"{R}/tcs_sh/particles.npz"); Lo = load(f"{R}/tcs_loose_sh/linked.npz"); Lf = load(f"{R}/legacy_full/linked.npz")
core = (P["pt"] > 1e4) & (np.abs(j["jeteta"]) < 1.2) & (j["jetdr"] < 0.02) & (P["prodr"] < 300) & (j["jetpt"] >= 2.5e6)
rec = core & (Lo["prob"] > 0.5) & (S["trkprob"] <= 0.5)
print("core 2.5-5 TeV:", core.sum(), " found by loose_sh, not by sh:", rec.sum(), f"({100*rec.sum()/core.sum():.1f}%)")
ncl = Lo["npix"] + Lo["nstrip"]
c = {"pixel hits < 3": Lo["npix"] < 3, "clusters < 9": ncl < 9, "holes > 1": Lo["nholes"] > 1, "outliers > 1": Lo["noutl"] > 1}
for k, m in c.items(): print(f"  {k:16s} {100*m[rec].mean():5.1f}%")
anyc = np.any([m for m in c.values()], axis=0)
print(f"  fails none (recovered by shared hits only / ordering) {100*(~anyc)[rec].mean():5.1f}%")
print(f"  mean: pix {Lo['npix'][rec].mean():.1f} strip {Lo['nstrip'][rec].mean():.1f} holes {Lo['nholes'][rec].mean():.2f} outl {Lo['noutl'][rec].mean():.2f} shared {Lo['nshared'][rec].mean():.1f}  prodr median {np.median(P['prodr'][rec]):.1f} mm")
f = rec & (Lf["prob"] > 0.5)
print(f"  same particles in legacy: found {100*f.sum()/rec.sum():.1f}%; legacy track pix {Lf['npix'][f].mean():.1f} strip {Lf['nstrip'][f].mean():.1f} holes {Lf['nholes'][f].mean():.2f} shared {Lf['nshared'][f].mean():.1f}")
g = core & (Lf["prob"] > 0.5)
print(f"  all legacy core tracks: pix {Lf['npix'][g].mean():.1f} strip {Lf['nstrip'][g].mean():.1f} holes {Lf['nholes'][g].mean():.2f} shared {Lf['nshared'][g].mean():.2f}")
