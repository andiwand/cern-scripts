#!/usr/bin/env python3
"""Pixel GBTS seeds of core particles against what the truth allows: pixel layers (volume, layer) holding a cluster of
the particle, alone or merged with another particle; pure / matched pixel (PPP) and strip (SSS) seeds.
A pixel GBTS seed needs >= 4 space points on distinct layers (minSeedLevel 3, addTriplets off), or 3 after a split.
Reuses the parsing of ckfdiag.py.
usage: gbtsreach.py <obs run dir> <legacy dir> <path to ckfdiag.py>
"""
import sys, collections
CK = sys.argv.pop(3); exec(open(CK).read().split("# chi2 cuts seen in the data")[0])


def pct(a, b):
    return f"{100 * a / b:5.1f}" if b else "    -"


rows = []  # per core particle
for evn, e in E.items():
    M = e["M"]
    own = collections.defaultdict(set)
    for g, (det, gid, uids) in M.items():
        for u in uids:
            if u in targets[evn]:
                own[u].add(g)
    for u, k in targets[evn].items():
        og = own[u]
        lay_any, lay_alone = set(), set()
        for g in og:
            det, gid, uids = M[g]
            if det != 0:
                continue
            L = tuple(gid.split(":")[:2])
            lay_any.add(L)
            if len(set(uids)) == 1:
                lay_alone.add(L)
        best = {}
        for s in e["S"]:
            t = "pix" if s["type"].startswith("P") else "strip"
            n = len(s["meas"]); c = sum(1 for g in s["meas"] if g in og)
            q = "pure" if c == n and c >= 3 else "matched" if c >= 3 and 2 * c >= n else None
            if q and best.get(t) != "pure":
                best[t] = q
        rows.append({"found": bool(P["trkprob"][k] > 0.5), "leg": bool(legfound[k]), "nany": len(lay_any),
                     "nalone": len(lay_alone), "pix": best.get("pix"), "strip": best.get("strip")})

N = len(rows)
print(f"core particles {N}")
print("\npixel layers with a cluster of the particle (any = alone or merged)")
print(f"{'n layers':>9s} {'any':>7s} {'alone':>7s}")
for n in range(0, 8):
    a = sum(r["nany"] == n for r in rows) if n < 7 else sum(r["nany"] >= n for r in rows)
    b = sum(r["nalone"] == n for r in rows) if n < 7 else sum(r["nalone"] >= n for r in rows)
    print(f"{('>=' if n == 7 else '') + str(n):>9s} {pct(a, N):>7s} {pct(b, N):>7s}")

print("\npixel seed of the particle by its pixel layers (% of the row)")
print(f"{'class':34s} {'n':>6s} {'pure':>6s} {'matched only':>13s} {'none':>6s} {'found':>6s} {'legacy':>7s}")
cls = [("< 4 layers", lambda r: r["nany"] < 4),
       (">= 4 layers, < 4 alone", lambda r: r["nany"] >= 4 and r["nalone"] < 4),
       (">= 4 layers alone", lambda r: r["nalone"] >= 4),
       ("all", lambda r: True)]
for name, f in cls:
    s = [r for r in rows if f(r)]
    n = len(s)
    print(f"{name:34s} {n:6d} {pct(sum(r['pix'] == 'pure' for r in s), n):>6s} "
          f"{pct(sum(r['pix'] == 'matched' for r in s), n):>13s} {pct(sum(r['pix'] is None for r in s), n):>6s} "
          f"{pct(sum(r['found'] for r in s), n):>6s} {pct(sum(r['leg'] for r in s), n):>7s}")

print("\ngap particles (legacy found, ACTS lost): pixel layers and seeds (% of gap)")
g = [r for r in rows if r["leg"] and not r["found"]]
G = len(g)
print(f"gap {G} ({pct(G, N)}% of core)")
for name, f in cls[:3]:
    s = [r for r in g if f(r)]
    print(f"  {name:32s} {pct(len(s), G)}   pure pixel seed {pct(sum(r['pix'] == 'pure' for r in s), len(s))}  "
          f"no pure pixel seed {pct(sum(r['pix'] != 'pure' for r in s), len(s))}")
print(f"  pure pixel seed any {pct(sum(r['pix'] == 'pure' for r in g), G)}, pure strip seed {pct(sum(r['strip'] == 'pure' for r in g), G)}")
reach = [r for r in rows if r["nany"] >= 4]
print(f"\nceiling: >= 4 pixel layers with an own cluster {pct(len(reach), N)}% of core; "
      f"pure pixel seed {pct(sum(r['pix'] == 'pure' for r in rows), N)}% of core")
