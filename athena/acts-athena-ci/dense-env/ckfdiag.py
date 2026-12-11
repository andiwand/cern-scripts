#!/usr/bin/env python3
"""Where the CKF loses jet-core particles, from the TruthTrackObserverTool dump (ckftruth.txt).

For every core particle (pT > 10 GeV, jet |eta| < 1.2, dR(jet, particle) < 0.02, r_prod < 300 mm, jet pT
2.5-5 TeV): its matched seeds (>= 3 and >= 50% of the seed's clusters from the particle), what happened
to each (skipped as duplicate, dropped by the branch stopper, failed selection, failed the shared-hit
cut, stored), and on every pixel surface with a cluster of the particle what the CKF did there.

usage: ckfdiag.py <obs run dir> <dir with jets.npz and particles.npz of the same events (legacy)>
"""
import collections
import math
import sys

import numpy as np

D, J = sys.argv[1], sys.argv[2]
PT_LO = float(sys.argv[3]) if len(sys.argv) > 3 else 2.5e6


def load(p):
    a = dict(np.load(p))
    o = np.lexsort((a["index"], a["event"]))
    return {k: v[o] for k, v in a.items() if v.ndim and len(v) == len(o)}


P = load(f"{D}/particles.npz")
U = load(f"{D}/uidmap.npz")
Lp = load(f"{J}/particles.npz")
Jt = load(f"{J}/../legacy/jets.npz")  # same particle rows in every variant of the run
assert (U["index"] == P["index"]).all()
jkey = {(int(e), int(i)): k for k, (e, i) in enumerate(zip(Lp["event"], Lp["index"]))}
rows = [jkey[(int(e), int(i))] for e, i in zip(P["event"], P["index"])]
jet = {k: Jt[k][rows] for k in ("jetpt", "jeteta", "jetdr")}
legfound = Lp["trkprob"][rows] > 0.5
core = (P["pt"] > 1e4) & (np.abs(jet["jeteta"]) < 1.2) & (jet["jetdr"] < 0.02) & (P["prodr"] < 300) & (jet["jetpt"] >= PT_LO)
targets = collections.defaultdict(dict)  # event -> uid -> row
for k in np.flatnonzero(core):
    targets[int(P["event"][k])][int(U["uid"][k])] = k

# --- parse the dump, keep events with targets
ev = None
E = {}
for line in open(f"{D}/ckftruth.txt"):
    c = line[0]
    if c == "E":
        ev = int(line.split()[1])
        cur = {"M": {}, "S": []} if ev in targets else None
        if cur is not None:
            E[ev] = cur
        continue
    if cur is None:
        continue
    if c == "M":
        f = line.split()
        cur["M"][int(f[1])] = (int(f[2]), f[3], tuple(int(u) for u in f[4:]))
    elif c == "S":
        f = line.split()
        cur["S"].append({"type": f[1], "pt": float(f[3]), "meas": [int(x) for x in f[5:]], "X": [], "K": []})
    elif c == "X":
        cur["S"][-1]["X"].append(line)
    elif c == "K":
        cur["S"][-1]["K"].append(line)


def parseX(line):
    a, _, b = line.partition("|")
    f = a.split()
    x = {"tidx": int(f[1]), "status": int(f[2]), "det": int(f[3]), "gid": f[4], "type": f[5], "chosen": int(f[6]),
         "chi2": float(f[7]), "nmeas": int(f[8]), "nholes": int(f[9]), "noutl": int(f[10]), "cands": {}}
    if b:
        g = b.split()
        x["perr"] = (float(g[0]), float(g[1]))
        for c in g[2:]:
            i, chi2, dx, dy = c.split(":")
            x["cands"][int(i)] = (float(chi2), float(dx), float(dy))
    return x


def parseK(line):
    a, _, b = line.partition("|")
    f = a.split()
    return {"status": int(f[2]), "nmeas": int(f[3]), "nholes": int(f[4]), "noutl": int(f[5]), "nshared": int(f[6]),
            "items": b.split()}


# chi2 cuts seen in the data
mchi, ochi = [], []
for e in list(E.values())[:50]:
    for s in e["S"]:
        for l in s["X"]:
            x = parseX(l)
            if x["det"] == 0 and x["type"] == "m" and x["nmeas"] > 3:
                mchi.append(x["chi2"])
            if x["det"] == 0 and x["type"] == "o":
                ochi.append(x["chi2"])
CUT = max(mchi) if mchi else 0
print(f"pixel chi2: max of measurements {CUT:.1f}, outliers {min(ochi) if ochi else -1:.1f}-{max(ochi) if ochi else -1:.1f}")

RANK = ["stored", "shared-hit cut", "failed selection", "extrapolation", "dropped by branch stopper", "duplicate seed"]
W = {0: 10, 1: 5}  # truth-match weights, pixel / strip


def classify(e, og, s, M):
    """Per own pixel cluster: what the CKF did on its surface; candidate summary."""
    X = [parseX(l) for l in s["X"]]
    bysurf = collections.defaultdict(list)
    bylayer = set()
    for x in X:
        if x["det"] == 0:
            bysurf[x["gid"]].append(x)
            bylayer.add(x["gid"].rsplit(":", 1)[0])
    cats = []
    for g in og:
        det, gid, uids = M[g]
        if det != 0:
            continue
        xs = bysurf.get(gid, [])
        mg = len(uids) > 1
        if any(x["type"] == "m" and x["chosen"] in og for x in xs):
            cats.append(("own picked", mg, None))
            continue
        cand = [x for x in xs if g in x["cands"]]
        oc = cand[0]["cands"][g] if cand else None
        if any(x["type"] == "m" for x in xs):
            c = "neighbour picked"
        elif oc is not None and oc[0] > CUT:
            c = "own chi2 > cut"
        elif xs:
            c = "visited, other"
        elif gid.rsplit(":", 1)[0] in bylayer:
            c = "other module of layer"
        else:
            c = "layer not reached"
        z = None
        if oc is not None and cand:
            pe = cand[0].get("perr", (1, 1))
            z = abs(oc[2]) / pe[1] > abs(oc[1]) / pe[0]
        cats.append((c, mg, z))
    # strip pass purity: first-pass measurements (status < 1024) that are the particle's
    first = [x for x in X if x["status"] < 1024 and x["type"] == "m"]
    pur = sum(1 for x in first if x["chosen"] in og) / len(first) if first else math.nan
    # first pixel state of the second pass
    sec = [x for x in X if x["status"] >= 1024 and x["det"] == 0 and x["type"] in "mho"]
    fp = None
    if sec:
        x = sec[0]
        fp = "own" if (x["type"] == "m" and x["chosen"] in og) else "neighbour" if x["type"] == "m" else x["type"]
    return cats, pur, fp


fate = collections.Counter()
legf = collections.Counter()
ncore = 0
nfound = 0
pix = {k: collections.Counter() for k in ("found", "lost")}
pcause = collections.Counter()
pur = {k: [] for k in ("found SSS", "lost SSS", "found PPP", "lost PPP")}
firstpix = {k: collections.Counter() for k in ("found SSS", "lost SSS")}
zdom = collections.Counter()
selwhy = collections.Counter()
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]:
                own[u].add(g)
    for u, k in targets[evn].items():
        ncore += 1
        found = bool(P["trkprob"][k] > 0.5)
        nfound += found
        og = own[u]
        best, bseed = None, None
        for s in e["S"]:
            n = len(s["meas"])
            c = sum(1 for g in s["meas"] if g in og)
            if not (c >= 3 and 2 * c >= n):
                continue
            if not s["X"] and not s["K"]:
                f = "duplicate seed"
            elif not s["K"]:
                f = "dropped by branch stopper"
            else:
                st = [parseK(l)["status"] for l in s["K"]]
                f = ("stored" if 1 in st else "shared-hit cut" if 256 in st else "failed selection" if 128 in st
                     else "extrapolation")
            if best is None or RANK.index(f) < RANK.index(best) or (f == best and len(s["X"]) > len(bseed["X"])):
                best, bseed = f, s
        f = best or "no matched seed"
        key = ("found" if found else "lost", f)
        fate[key] += 1
        legf[key] += bool(legfound[k])
        if bseed is None or not bseed["X"]:
            continue
        cats, pr, fp = classify(e, og, bseed, M)
        tag = ("found " if found else "lost ") + bseed["type"]
        pur[tag].append(pr)
        if bseed["type"] == "SSS":
            firstpix[tag][fp] += 1
        for c, mg, z in cats:
            pix["found" if found else "lost"][(c, mg)] += 1
            if not found and c == "own chi2 > cut":
                zdom["z (loc1)" if z else "r-phi (loc0)"] += 1
        if not found:
            n_own = sum(1 for c, _, _ in cats if c == "own picked")
            n_chi = sum(1 for c, _, _ in cats if c == "own chi2 > cut")
            n_nb = sum(1 for c, _, _ in cats if c == "neighbour picked")
            n_nr = sum(1 for c, _, _ in cats if c in ("layer not reached", "other module of layer", "visited, other"))
            main = max([("own chi2 > cut", n_chi), ("neighbour picked", n_nb), ("not reached", n_nr)], key=lambda t: t[1])
            pcause[(f, bseed["type"], "pixel hits ok" if n_own >= 3 else main[0] if main[1] else "no own pixel clusters")] += 1

print(f"\ncore particles (jet pT >= {PT_LO/1e6:.1f} TeV), {len(E)} events: {ncore}; ACTS {100*nfound/ncore:.1f}%, legacy {100*legfound[core].mean():.1f}%")
print("\nACTS fate (best matched seed), % of core particles, and % of core particles legacy finds in that class")
for (st, f), n in sorted(fate.items(), key=lambda t: (t[0][0], -t[1])):
    print(f"  {st:5s} {f:28s} {100*n/ncore:5.1f}%   legacy finds {100*legf[(st, f)]/ncore:5.1f}%")
print("\nlost with a candidate: class x seed type x pixel cause (% of core particles)")
for (f, st, c), n in sorted(pcause.items(), key=lambda t: -t[1]):
    print(f"  {f:28s} {st} {c:24s} {100*n/ncore:5.1f}%")
for k in ("found", "lost"):
    tot = sum(pix[k].values())
    print(f"\n{k}: own pixel clusters by CKF outcome on their surface ({tot})")
    agg = collections.Counter()
    for (c, mg), n in pix[k].items():
        agg[c] += n
    for c, n in agg.most_common():
        print(f"  {c:24s} {100*n/tot:5.1f}%  (merged: {100*pix[k][(c, True)]/max(1, n):4.1f}%)")
print("\nlost, own pixel cluster chi2 > cut: dominant residual", dict(zdom))
print("\nstrip/first-pass purity (fraction of first-pass measurements that are the particle's):")
for k, v in pur.items():
    a = np.array([x for x in v if x == x])
    if len(a):
        print(f"  {k:10s} n {len(a):5d} mean {a.mean():.2f}  <0.75: {100*(a<0.75).mean():4.1f}%  =1: {100*(a==1).mean():4.1f}%")
print("\nSSS seeds: first pixel state of the inward pass:")
for k, v in firstpix.items():
    t = sum(v.values())
    print(f"  {k}: " + ", ".join(f"{c} {100*n/t:.0f}%" for c, n in v.most_common()))

# --- foreign hits on lost candidates: seed or CKF, pixel or strip; own strip cluster on neighbour picks
SCUT = 49.0  # 1D chi2 cut (7 sigma); strip chi2 recomputed only for the strip barrel (volume 20)
seedpur = {k: [] for k in ("found SSS", "lost SSS", "found PPP", "lost PPP")}
foreign = collections.Counter()
nbstrip = {"found": collections.Counter(), "lost": collections.Counter()}
gap = collections.Counter()
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]:
                own[u].add(g)
    for u, k in targets[evn].items():
        found = bool(P["trkprob"][k] > 0.5)
        og = own[u]
        best, bseed, bf = None, None, None
        for s in e["S"]:
            n = len(s["meas"])
            c = sum(1 for g in s["meas"] if g in og)
            if not (c >= 3 and 2 * c >= n):
                continue
            if not s["X"] and not s["K"]:
                f = "duplicate seed"
            elif not s["K"]:
                f = "dropped by branch stopper"
            else:
                st = [parseK(l)["status"] for l in s["K"]]
                f = ("stored" if 1 in st else "shared-hit cut" if 256 in st else "failed selection" if 128 in st
                     else "extrapolation")
            if best is None or RANK.index(f) < RANK.index(best) or (f == best and len(s["X"]) > len(bseed["X"])):
                best, bseed = f, s
        tag = "found" if found else "lost"
        if bseed is None:
            gap[(tag, "no matched seed")] += 1 if (not found and legfound[k]) else 0
            continue
        sp = sum(1 for g in bseed["meas"] if g in og) / len(bseed["meas"])
        seedpur[f"{tag} {bseed['type']}"].append(sp)
        X = [parseX(l) for l in bseed["X"]]
        sm = set(bseed["meas"])
        nf = collections.Counter()
        for x in X:
            if x["type"] != "m":
                continue
            if x["chosen"] not in og:
                nf[("seed" if x["chosen"] in sm else "CKF") + (" pixel" if x["det"] == 0 else " strip")] += 1
                if x["det"] == 1 and x["gid"].startswith("20:"):
                    oc = [x["cands"][g][0] for g in x["cands"] if g in og]
                    nbstrip[tag]["own cluster not on surface" if not oc else "own chi2 > cut" if min(oc) > SCUT
                                 else "own compatible, neighbour lower chi2"] += 1
        if not found:
            for key, n in nf.items():
                foreign[key] += n
        if not found and legfound[k]:
            pure = sp == 1.0
            gap[(tag, best, bseed["type"], "seed pure" if pure else "seed has foreign hits")] += 1

print("\nseed purity (fraction of the matched seed's clusters from the particle):")
for kk, v in seedpur.items():
    a = np.array(v)
    if len(a):
        print(f"  {kk:10s} n {len(a):5d} mean {a.mean():.2f}  pure (=1): {100*(a==1).mean():4.1f}%")
tot = sum(foreign.values())
print(f"\nlost candidates: foreign measurements by origin ({tot})")
for kk, n in foreign.most_common():
    print(f"  {kk:14s} {100*n/tot:5.1f}%")
for kk in ("found", "lost"):
    t = sum(nbstrip[kk].values())
    print(f"\n{kk}: strip-barrel steps where a neighbour's cluster was picked ({t}):")
    for c, n in nbstrip[kk].most_common():
        print(f"  {c:40s} {100*n/t:5.1f}%")
print("\nthe gap: core particles legacy finds and ACTS loses, by ACTS class (% of core)")
s = 0
for kk, n in sorted(gap.items(), key=lambda t: -t[1]):
    s += n
    print(f"  {' / '.join(kk[1:]):70s} {100*n/ncore:5.1f}%")
both = sum(1 for evn in targets for u, k in targets[evn].items() if P["trkprob"][k] > 0.5 and not legfound[k])
print(f"  sum {100*s/ncore:.1f}%; ACTS-only found {100*both/ncore:.1f}%; net gap {100*(s-both)/ncore:.1f}%")
grp = collections.defaultdict(collections.Counter)
for kk, n in gap.items():
    if kk[1] == "no matched seed":
        grp["no matched seed"]["-"] += n
        continue
    _, f, st, pure = kk
    g = ("pure seed" if pure == "seed pure" else "strip seed with a foreign space point" if st == "SSS"
         else "pixel seed with a foreign cluster")
    grp[g][f] += n
print("\nthe gap by cause (% of core particles)")
out = {"ncore": ncore, "acts": 100 * nfound / ncore, "legacy": float(100 * legfound[core].mean()),
       "acts_only": 100 * both / ncore, "groups": {}}
for g, c in sorted(grp.items(), key=lambda t: -sum(t[1].values())):
    tot = sum(c.values())
    out["groups"][g] = {"total": 100 * tot / ncore, "by_class": {f: 100 * n / ncore for f, n in c.most_common()}}
    print(f"  {g:40s} {100*tot/ncore:5.1f}%   " + ", ".join(f"{f} {100*n/ncore:.1f}" for f, n in c.most_common()))
import json
json.dump(out, open(f"{D}/gap.json", "w"), indent=1)
