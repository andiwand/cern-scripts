#!/usr/bin/env python3
"""Count Z' clusters by truth class: 1 / 2 / 3+ particles, delta clusters, no truth.

Classes and multiplicity come from the study rows (prep2/zp_<i>.npz: cls, npart). The
leading particle of each cluster (largest SDO charge among particles with SiHits and
>= 1 ke, as in prep.py) is matched to the dump's truth record (tp_*) for the track
selection: generator particle (status 1; simulation particles carry 20001), charged, pT > 1 GeV, |eta| < 4,
production vertex r < 2 mm and |z| < 150 mm.

usage: count_classes.py <prep2 dir> <sim dir>
"""

import glob
import os
import sys
from multiprocessing import Pool

import numpy as np
import uproot

CHARGED = {11, 13, 211, 321, 2212, 3112, 3222, 3312, 3334, 15}


def leading(a, i):
    sdo = {}
    for u, ev, q in zip(a["dep_uid"][i], a["dep_evt"][i], a["dep_q"][i]):
        if u != 0:
            k = (int(ev), int(u))
            sdo[k] = sdo.get(k, 0.0) + q
    su, sv = a["sh_uid"][i], a["sh_evt"][i]
    keys = {k for k in zip(sv[su != 0].tolist(), su[su != 0].tolist()) if sdo.get(k, 0.0) >= 1000}
    return max(keys, key=lambda k: sdo[k]) if keys else None


BR = ["event", "dep_uid", "dep_evt", "dep_q", "sh_uid", "sh_evt", "tp_uid", "tp_evt", "tp_pdg", "tp_status", "tp_p", "tp_v"]


def chunk(args):
    f, sim = args
    tag = os.path.basename(f)[:-4]
    d = np.load(f)
    a = uproot.open(f"{sim}/{tag}/dump.root")["clusters"].arrays(BR, library="np")
    assert len(a["event"]) == len(d["cls"]), tag
    sel = np.zeros(len(d["cls"]), bool)
    for i in range(len(sel)):
        k = leading(a, i)
        if k is None:
            continue
        j = [n for n, (e, u) in enumerate(zip(a["tp_evt"][i], a["tp_uid"][i])) if (e, u) == k]
        if not j:
            continue
        j = j[0]
        px, py, pz = a["tp_p"][i][4 * j : 4 * j + 3]
        vx, vy, vz = a["tp_v"][i][3 * j : 3 * j + 3]
        pt = np.hypot(px, py)
        eta = np.arcsinh(pz / pt) if pt > 0 else 99.0
        sel[i] = (
            int(a["tp_status"][i][j]) == 1 and abs(int(a["tp_pdg"][i][j])) in CHARGED and pt > 1000.0 and abs(eta) < 4.0
            and np.hypot(vx, vy) < 2.0 and abs(vz) < 150.0
        )
    return len(np.unique(d["event"])), d["cls"], d["npart"], sel


def main():
    prep2, sim = sys.argv[1], sys.argv[2]
    files = [f for f in sorted(glob.glob(f"{prep2}/zp_*.npz")) if os.path.basename(f)[3:-4].isdigit()]
    with Pool(int(os.environ.get("NPROC", 16))) as pool:
        res = pool.map(chunk, [(f, sim) for f in files])
    nev = sum(r[0] for r in res)
    cls_all, npart_all, sel_all = ([r[k] for r in res] for k in (1, 2, 3))
    cls, npart, sel = np.concatenate(cls_all), np.concatenate(npart_all), np.concatenate(sel_all)
    print(f"events {nev}, clusters {len(cls)}")
    rows = [
        ("1 particle", cls <= 2), ("  clean", cls == 0), ("  delta", cls == 1), ("  other single", cls == 2),
        ("2 particles", (cls == 3) & (npart == 2)), ("3+ particles", (cls == 3) & (npart >= 3)),
        ("no truth", cls == 4), ("all", np.ones(len(cls), bool)),
    ]
    print(f"{'':16s} {'all':>10s} {'% all':>7s} {'on track':>10s} {'% on trk':>8s} {'% of row':>8s}")
    for name, m in rows:
        n, t = m.sum(), (m & sel).sum()
        print(f"{name:16s} {n:10d} {100 * n / len(cls):7.3f} {t:10d} {100 * t / sel.sum():8.3f} {100 * t / max(n, 1):8.2f}")


if __name__ == "__main__":
    main()
