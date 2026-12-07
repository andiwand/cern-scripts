#!/usr/bin/env python3
"""Module ring of every cluster, for the report's detector map.

Ring = (|bec|, layer, |eta_module|): the z-symmetric unit the map draws (|z| folded,
the report selects in |z| and r). Reads eta_module from the dumps (same row order as
prep2) and the global position from <data>/eta.npz.
Writes <data>/rings.npz: cluster_id, ring index; ring table (bec, layer, etamod, z and r
extent from the 1st-99th percentile of the cluster positions, mean |eta|).

usage: rings.py <sim dir> <data dir>
"""
import glob
import sys

import numpy as np
import uproot

sim, data = sys.argv[1:3]
eta = np.load(f"{data}/eta.npz")
ids, keys = [], []
for path in sorted(glob.glob(f"{sim}/zp_[0-9]*/dump.root"), key=lambda p: int(p.split("/")[-2][3:])):
    chunk = int(path.split("/")[-2][3:])
    t = uproot.open(path)["clusters"].arrays(["bec", "layer", "etamod"], library="np")
    ids.append(chunk * 10_000_000 + np.arange(len(t["bec"])))
    keys.append(np.stack([np.abs(t["bec"]), t["layer"], np.abs(t["etamod"])], 1))
ids, keys = np.concatenate(ids), np.concatenate(keys).astype(np.int16)
order = np.argsort(ids)
assert np.array_equal(ids[order], np.sort(eta["cluster_id"]))
ids, keys = ids[order], keys[order]
pos = {c: k for k, c in enumerate(eta["cluster_id"])}
idx = np.array([pos[c] for c in ids])
z, r, e = np.abs(eta["z"][idx]), eta["r"][idx], np.abs(eta["eta"][idx])
table, ring = np.unique(keys, axis=0, return_inverse=True)
ext = np.array([[*np.percentile(z[ring == k], [1, 99]), *np.percentile(r[ring == k], [1, 99]), e[ring == k].mean()]
                for k in range(len(table))])
np.savez_compressed(f"{data}/rings.npz", cluster_id=ids, ring=ring.astype(np.int16), table=table, extent=ext)
print(len(table), "rings")
