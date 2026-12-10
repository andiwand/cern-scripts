"""Core efficiency at jet pT 2.5-5 TeV per variant, by production radius; duplicates.
usage: variants.py <run>
"""
import numpy as np, sys
R = sys.argv[1]
def load(p):
    a = dict(np.load(p)); o = np.lexsort((a["index"], a["event"])); return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)}
j = load(f"{R}/legacy/jets.npz")
V = ["legacy_full", "tcs", "tcs_holes_sh", "tcs_outl_sh", "tcs_ncl_sh", "tcs_px0_sh", "tcs_loose", "tcs_loose_sh", "tcs_nofos", "tcs_nofos_sh", "tcs_noskip", "tcs_noskip_sh", "tcs_px1", "tcs_h2", "tcs_leg", "tcs_sh", "tcs_leg_sh", "tcs_b2_sh"]
P = {v: load(f"{R}/{v}/particles.npz") for v in V}
L = P["legacy_full"]
core = (L["pt"] > 1e4) & (np.abs(j["jeteta"]) < 1.2) & (j["jetdr"] < 0.02) & (L["prodr"] < 300)
allp = np.ones(len(L["pt"]), bool)
rb = [(0, 2), (2, 60), (60, 150), (150, 300)]
print(f"{'variant':12s} {'all':>6s} {'dup':>5s} | core 2.5-5 TeV: {'all':>6s} {'dup':>5s} " + " ".join(f"{f'r {lo}-{hi}':>9s}" for lo, hi in rb))
for v in V:
    p = P[v]; t = p["trkprob"] > 0.5; d = p["ntrk"] > 1
    s = core & (j["jetpt"] >= 2.5e6)
    row = f"{v:12s} {100*t.mean():6.2f} {100*d.mean():5.2f} |                 {100*t[s].mean():6.1f} {100*d[s].mean():5.1f} "
    row += " ".join(f"{100*t[s & (L['prodr']>=lo) & (L['prodr']<hi)].mean():9.1f}" for lo, hi in rb)
    print(row)
s = core & (j["jetpt"] >= 2.5e6)
print("n per r bin", [int((s & (L['prodr']>=lo) & (L['prodr']<hi)).sum()) for lo, hi in rb])
for lo, hi in [(0, 1000), (1000, 2500), (2500, 5000)]:
    s = core & (j["jetpt"] >= lo*1e3) & (j["jetpt"] < hi*1e3)
    print(f"core jet pT {lo}-{hi}:", "  ".join(f"{v} {100*(P[v]['trkprob'][s]>0.5).mean():.1f}" for v in V))
