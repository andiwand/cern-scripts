#!/usr/bin/env python3
"""Gap particles (core, legacy finds, ACTS loses): what legacy's track holds vs what the truth offers vs what the
ACTS candidate picked. Legacy: best linked track (linked.npz of the legacy run: probability, pixel / strip hits,
shared, holes, outliers). Truth: the particle's own pixel clusters in the observer dump, merged (> 1 particle) or not.
ACTS: the candidate of the best matched seed (as ckfdiag.py): own / foreign pixel clusters picked, seed purity.
The minimum number of foreign hits on the legacy track follows from the match probability (pixel weight 10, strip 5).
Reuses the parsing of ckfdiag.py.
usage: gaphits.py <obs run dir> <legacy dir> <path to ckfdiag.py>
"""
import sys, collections
CK = sys.argv.pop(3); exec(open(CK).read().split("# chi2 cuts seen in the data")[0])

Lk = load(f"{J}/linked.npz")
lkey = {(int(e), int(i)): k for k, (e, i) in enumerate(zip(Lk["event"], Lk["index"]))}
RANK = ["stored", "shared-hit cut", "failed selection", "extrapolation", "dropped by branch stopper", "duplicate seed"]


def fateof(s):
    if not s["X"] and not s["K"]:
        return "duplicate seed"
    if not s["K"]:
        return "dropped by branch stopper"
    st = [parseK(l)["status"] for l in s["K"]]
    return "stored" if 1 in st else "shared-hit cut" if 256 in st else "failed selection" if 128 in st else "extrapolation"


rows = []
mclu = collections.Counter()  # own pixel clusters of all core particles: merged or alone
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]:
                own[u].add(g)
    for u, k in targets[evn].items():
        og = own[u]
        pixc = [g for g in og if M[g][0] == 0]
        nmerged = sum(1 for g in pixc if len(set(M[g][2])) > 1)
        mclu["merged"] += nmerged
        mclu["alone"] += len(pixc) - nmerged
        found, leg = bool(P["trkprob"][k] > 0.5), bool(legfound[k])
        if found or not leg:
            continue
        best, bseed = None, None
        for s in e["S"]:
            n = len(s["meas"]); c = sum(1 for g in s["meas"] if g in og)
            if c >= 3 and 2 * c >= n:
                f = fateof(s)
                if best is None or RANK.index(f) < RANK.index(best) or (f == best and len(s["X"]) > len(bseed["X"])):
                    best, bseed = f, s
        r = {"ownpix": len(pixc), "ownlay": len({M[g][1].rsplit(":", 1)[0] for g in pixc}), "merged": nmerged,
             "fate": best or "no matched seed"}
        lk = lkey[(int(P["event"][k]), int(P["index"][k]))]
        p, npx, nst = float(Lk["prob"][lk]), int(Lk["npix"][lk]), int(Lk["nstrip"][lk])
        wf = (1 - p) * (10 * npx + 5 * nst)  # foreign weight on the legacy track
        r.update(lp=p, lpix=npx, lstr=nst, lsh=int(Lk["nshared"][lk]), lhol=int(Lk["nholes"][lk]),
                 lmin_foreign=0 if wf < 0.5 else max(1, round(wf / 10)), lclean=wf < 0.5)
        if bseed is not None and bseed["X"]:
            X = [parseX(l) for l in bseed["X"]]
            sm = set(bseed["meas"])
            mp = {x["chosen"] for x in X if x["type"] == "m" and x["det"] == 0}
            r.update(type=bseed["type"], seedpure=all(g in og for g in bseed["meas"]),
                     aown=len(mp & og), aforeign=len(mp - og), aforeign_seed=len((mp - og) & sm),
                     astrip_foreign=len({x["chosen"] for x in X if x["type"] == "m" and x["det"] == 1} - og))
        rows.append(r)


def pct(a, b):
    return f"{100 * a / b:5.1f}" if b else "    -"


cf = [k for ev in targets for k in targets[ev].values() if P["trkprob"][k] > 0.5]
print(f"core: found {len(cf)}, with > 1 track (duplicates) {pct(sum(P['ntrk'][k] > 1 for k in cf), len(cf))}%")
tot = mclu["merged"] + mclu["alone"]
print(f"own pixel clusters of all core particles: {tot}, merged with another particle {pct(mclu['merged'], tot)}%")
G = len(rows)
print(f"gap particles {G}")
print("\nlegacy track on the gap particles")
print(f"  pixel hits: mean {sum(r['lpix'] for r in rows)/G:.1f}; <3: {pct(sum(r['lpix'] < 3 for r in rows), G)}%; "
      f"strip hits mean {sum(r['lstr'] for r in rows)/G:.1f}")
print(f"  all hits own (prob 1): {pct(sum(r['lclean'] for r in rows), G)}%; >=1 foreign: "
      f"{pct(sum(not r['lclean'] for r in rows), G)}%; >=2 foreign: {pct(sum(r['lmin_foreign'] >= 2 for r in rows), G)}%")
print(f"  shared hits mean {sum(r['lsh'] for r in rows)/G:.1f}; holes mean {sum(r['lhol'] for r in rows)/G:.2f}")
print(f"  legacy pixel hits vs own pixel clusters in truth: more {pct(sum(r['lpix'] > r['ownpix'] for r in rows), G)}%, "
      f"equal {pct(sum(r['lpix'] == r['ownpix'] for r in rows), G)}%, fewer {pct(sum(r['lpix'] < r['ownpix'] for r in rows), G)}%")
print(f"  truth: own pixel clusters mean {sum(r['ownpix'] for r in rows)/G:.1f}, own pixel layers mean "
      f"{sum(r['ownlay'] for r in rows)/G:.1f}, merged {pct(sum(r['merged'] for r in rows), sum(r['ownpix'] for r in rows))}% of them")

c = [r for r in rows if "aown" in r]
print(f"\nACTS candidate of the best matched seed ({len(c)} of {G}; the rest: no matched seed or no CKF run)")
print(f"{'':40s} {'n':>5s} {'own px':>7s} {'foreign px':>10s} {'of which seed':>13s} {'foreign strip':>13s} {'leg px':>7s} {'leg clean':>9s}")
grp = collections.defaultdict(list)
for r in c:
    grp[(r["type"], "pure seed" if r["seedpure"] else "foreign in seed")].append(r)
grp[("all", "")] = c
for (t, q), s in sorted(grp.items()):
    n = len(s)
    print(f"{t + ' ' + q:40s} {n:5d} {sum(r['aown'] for r in s)/n:7.2f} {sum(r['aforeign'] for r in s)/n:10.2f} "
          f"{sum(r['aforeign_seed'] for r in s)/n:13.2f} {sum(r['astrip_foreign'] for r in s)/n:13.2f} "
          f"{sum(r['lpix'] for r in s)/n:7.2f} {pct(sum(r['lclean'] for r in s), n):>9s}")
print("\nACTS own pixel clusters picked vs legacy pixel hits (gap particles with a candidate, % of them)")
print(f"{'ACTS own px':>12s} " + " ".join(f"{'leg ' + str(i):>7s}" for i in ("0-2", "3-4", "5+")))
for lo, hi in ((0, 0), (1, 2), (3, 4), (5, 99)):
    s = [r for r in c if lo <= r["aown"] <= hi]
    lab = f"{lo}" if lo == hi else f"{lo}-{hi}" if hi < 99 else f"{lo}+"
    print(f"{lab:>12s} " + " ".join(f"{pct(sum(a <= r['lpix'] <= b for r in s), len(c)):>7s}" for a, b in ((0, 2), (3, 4), (5, 99))))
print("\nfate of the gap particles:", ", ".join(f"{f} {pct(n, G)}%" for f, n in collections.Counter(r['fate'] for r in rows).most_common()))
