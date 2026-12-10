#!/usr/bin/env python3
"""Core efficiency (particles pT > 10 GeV, dR(jet) < 0.02, jet |eta| < 1.2) split by production radius, legacy vs tcs.
usage: prodr.py <run dir>   (needs legacy/jets.npz, legacy/ and tcs/particles.npz)"""
import numpy as np
import sys
R = sys.argv[1]
def load(p):
    a=dict(np.load(p)); o=np.lexsort((a["index"],a["event"])); return {k:v[o] for k,v in a.items() if v.ndim and len(v)==len(o)}
j=load(f"{R}/legacy/jets.npz"); L=load(f"{R}/legacy/particles.npz"); T=load(f"{R}/tcs/particles.npz")
core=(L["pt"]>1e4)&(np.abs(j["jeteta"])<1.2)&(j["jetdr"]<0.02)
for lo,hi in [(0,1000),(1000,2500),(2500,5000)]:
    s=core&(j["jetpt"]>=lo*1e3)&(j["jetpt"]<hi*1e3)
    print(f"jet pT {lo}-{hi}: n={s.sum()}")
    for name,c in [("prodr<2",L["prodr"]<2),("2-300",(L["prodr"]>=2)&(L["prodr"]<300)),(">=300",L["prodr"]>=300)]:
        m=s&c
        print(f"   {name:7s} frac {m.sum()/s.sum():.3f}  legacy {100*(L['trkprob'][m]>0.5).mean():.1f}  tcs {100*(T['trkprob'][m]>0.5).mean():.1f}  seed {100*((T['seedpix'][m]>0)|(T['seedstrip'][m]>0)).mean():.1f}  mindr med {np.median(L['mindr'][m]):.4f}")
    m=s&(L["prodr"]<300)
    print(f"   IDPVM-like r<300: legacy {100*(L['trkprob'][m]>0.5).mean():.1f} tcs {100*(T['trkprob'][m]>0.5).mean():.1f}")
    # low-prob tracks: particle has a track with prob in (0.3,0.5]? not stored; use trkprob of best >0.5 only
