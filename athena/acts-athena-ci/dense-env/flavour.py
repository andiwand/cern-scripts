import numpy as np, sys
R = sys.argv[1]
def load(p):
    a = dict(np.load(p)); o = np.lexsort((a["index"], a["event"])); return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)}
j = load(f"{R}/legacy/jets.npz"); A = load(f"{R}/legacy/ancestry.npz")
P = {v: load(f"{R}/{v}/particles.npz") for v in ["legacy_full", "tcs"]}
assert np.array_equal(A["index"], j["index"]) and np.array_equal(A["event"], j["event"])
L = P["legacy_full"]
base = (L["pt"] > 1e4) & (np.abs(j["jeteta"]) < 1.2) & (j["jetdr"] < 0.02) & (L["prodr"] < 300)
b, c, lp = A["banc"] > 0, (A["canc"] > 0) & ~(A["banc"] > 0), A["longpar"] > 0
light = ~b & ~c & ~lp
cls = [("b-hadron descendant", b & ~lp), ("c-hadron (no b)", c & ~lp), ("long-lived parent (Ks, Λ, ...)", lp), ("light, prompt", light)]
for lo, hi in [(0, 1000), (1000, 2500), (2500, 5000)]:
    s = base & (j["jetpt"] >= lo * 1e3) & (j["jetpt"] < hi * 1e3)
    print(f"jet pT {lo}-{hi} GeV: core particles {s.sum()}")
    for name, m in cls:
        mm = s & m
        if mm.sum() == 0: continue
        print(f"   {name:32s} frac {100*mm.sum()/s.sum():5.1f}%  legacy {100*(L['trkprob'][mm]>0.5).mean():5.1f}  ACTS {100*(P['tcs']['trkprob'][mm]>0.5).mean():5.1f}  median r_prod {np.median(L['prodr'][mm]):6.2f} mm")
    prim = s & ~lp
    print(f"   ATLAS 'primary' (no long-lived parent): legacy {100*(L['trkprob'][prim]>0.5).mean():.1f}  ACTS {100*(P['tcs']['trkprob'][prim]>0.5).mean():.1f}")
print("\nby Z' decay, core, all ancestry; track efficiency legacy / ACTS per jet pT range 0-1 / 1-2.5 / 2.5-5 TeV")
for name, q in [("light (u, d, s)", np.isin(A["zdecay"], [1, 2, 3])), ("c", A["zdecay"] == 4), ("b", A["zdecay"] == 5)]:
    out = []
    for lo, hi in [(0, 1000), (1000, 2500), (2500, 5000)]:
        s = base & q & (j["jetpt"] >= lo * 1e3) & (j["jetpt"] < hi * 1e3)
        out.append(f"{100*(L['trkprob'][s]>0.5).mean():5.1f} / {100*(P['tcs']['trkprob'][s]>0.5).mean():5.1f} (n {s.sum()})")
    print(f"   {name:16s}", " | ".join(out))
