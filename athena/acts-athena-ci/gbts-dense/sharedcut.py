#!/usr/bin/env python3
"""Core particles legacy finds and ACTS loses at the shared-hit cut: which of the rejected track's measurements are shared
(also on a stored track of the event), pixel or strip, merged (cluster truth from > 1 particle) or not, the particle's own
or foreign. And whether the track would pass if merged clusters did not count as shared (MaximumSharedHits 3).
Reuses the parsing of ckfdiag.py.
usage: sharedcut.py <obs run dir> <legacy dir> <path to ckfdiag.py> [max shared, default 3]
"""
import sys, collections
CK = sys.argv.pop(3); MAXS = int(sys.argv.pop(3)) if len(sys.argv) > 3 else 3
exec(open(CK).read().split("# chi2 cuts seen in the data")[0])
RANK = ["stored", "shared-hit cut", "failed selection", "extrapolation", "dropped by branch stopper", "duplicate seed"]


def fateof(s):
    if not s["X"] and not s["K"]:
        return "duplicate seed"
    if not s["K"]:
        return "dropped by branch stopper"
    st = [parseK(l)["status"] for l in s["K"]]
    return "stored" if 1 in st else "shared-hit cut" if 256 in st else "failed selection" if 128 in st else "extrapolation"


def meas(k):
    return {int(x[1:]) for x in k["items"] if x[0] == "m"}


cat = collections.Counter()
ntrk = collections.Counter()
passes = collections.Counter()
nsh = []
for evn, e in E.items():
    M = e["M"]
    used = collections.Counter()
    for s in e["S"]:
        for l in s["K"]:
            k = parseK(l)
            if k["status"] == 1:
                used.update(meas(k))
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]:
                own[u].add(g)
    for u, kk in targets[evn].items():
        if P["trkprob"][kk] > 0.5 or not legfound[kk]:
            continue
        og = own[u]
        best, bseed = None, None
        for s in e["S"]:
            n = len(s["meas"]); c = sum(1 for g in s["meas"] if g in og)
            if c >= 3 and 2 * c >= n:
                f = fateof(s)
                if best is None or RANK.index(f) < RANK.index(best) or (f == best and len(s["X"]) > len(bseed["X"])):
                    best, bseed = f, s
        if best != "shared-hit cut":
            continue
        pure = all(g in og for g in bseed["meas"])
        klass = ("pixel seed" if bseed["type"].startswith("P") else "strip seed") + (", pure" if pure else ", foreign")
        k = next(parseK(l) for l in bseed["K"] if parseK(l)["status"] == 256)
        sh = [g for g in meas(k) if used[g]]
        ntrk[klass] += 1
        nonmerged = 0
        for g in sh:
            det, gid, uids = M.get(g, (-1, "", ()))
            merged = len(set(uids)) > 1
            c = ("pixel" if det == 0 else "strip") + (", merged" if merged else ", one particle") + (
                ", own" if g in og else ", foreign")
            cat[(klass, c)] += 1
            nonmerged += not merged
        nsh.append(len(sh))
        passes[(klass, nonmerged <= MAXS)] += 1

print(f"gap particles lost at the shared-hit cut (best matched seed): {sum(ntrk.values())}")
for klass, n in ntrk.most_common():
    tot = sum(v for (kl, _), v in cat.items() if kl == klass)
    print(f"\n{klass}: {n} particles, {tot / n:.1f} shared measurements per track; pass if merged clusters are not counted: "
          f"{100 * passes[(klass, True)] / n:.0f}%")
    for (kl, c), v in sorted(cat.items(), key=lambda t: -t[1]):
        if kl == klass:
            print(f"  {c:32s} {100 * v / tot:5.1f}%")
