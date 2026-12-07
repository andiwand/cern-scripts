#!/usr/bin/env python3
"""Multi-particle clusters and global eta for the validation.

1. <out>/multi/{train,test}/zp_<i>.h5: clusters with >= 2 particles (study class 3,
   |tan phi| < 20, |tan theta| < 50), min(npart, 3) particles, as the study's number
   network labels them (clip(npart, 2, 3)). Positions are clipped into +-3.4 px so that
   pixsplit's particle_max cut does not change the multiplicity label.
2. <out>/eta.npz: cluster_id -> global eta, r, z, total charge for every cluster in the converted
   single and multi files, from the module centre and axes in the dump (geo branch).

usage: convert_extra.py <prep2 dir> <sim dir> <out dir>
"""
import glob
import os
import sys

import h5py
import numpy as np
import uproot

from convert import H, ORIGIN, vlen

src, sim, out = sys.argv[1:4]
keys = ["event", "cls", "npart", "bec", "layer", "thick", "tanla", "hpd", "cx", "cy", "px", "py", "tanphi", "tantheta",
        "nphi", "neta", "Q", "pitx", "pity", "mtx", "mty", "qtot", "locx", "locy"]
for split in ("train", "test"):
    os.makedirs(f"{out}/multi/{split}", exist_ok=True)
ids_all, eta_all, r_all, z_all, q_all = [], [], [], [], []
for path in sorted(glob.glob(f"{src}/zp_[0-9]*.npz"), key=lambda p: int(p.split("_")[-1][:-4])):
    chunk = int(path.split("_")[-1][:-4])
    z = np.load(path)
    d = {k: z[k] for k in keys}
    n = len(d["event"])
    # global position of every row: centre + locx * phiAxis + locy * etaAxis
    geo = uproot.open(f"{sim}/zp_{chunk}/dump.root")["clusters"]["geo"].array(library="np")
    assert len(geo) == n, (path, len(geo), n)
    g = np.stack([v[:12] for v in geo])
    pos = g[:, 0:3] + d["locx"][:, None] * g[:, 3:6] + d["locy"][:, None] * g[:, 6:9]
    r = np.hypot(pos[:, 0], pos[:, 1])
    eta = np.arcsinh(pos[:, 2] / r)
    ids_all.append(chunk * 10_000_000 + np.arange(n))
    eta_all.append(eta)
    r_all.append(r)
    z_all.append(pos[:, 2])
    q_all.append(d["qtot"])

    multi = (d["cls"] == 3) & (np.abs(d["tanphi"]) < 20) & (np.abs(d["tantheta"]) < 50) & (d["npart"] >= 2)
    test = d["event"] % 5 == 0
    for split, sel in (("train", multi & ~test), ("test", multi & test)):
        idx = np.nonzero(sel)[0]
        m = len(idx)
        k = np.minimum(d["npart"][idx], 3)
        px = np.clip((d["mtx"][idx] - d["cx"][idx, None]) / d["px"][idx, None], -3.4, 3.4)
        py = np.clip((d["mty"][idx] - d["cy"][idx, None]) / d["py"][idx, None], -3.4, 3.4)
        Q = d["Q"][idx].astype(np.float32) * 1000.0
        rows, cols, charges = [], [], []
        for i in range(m):
            rr, cc = np.nonzero(Q[i])
            rows.append(rr - H + ORIGIN)
            cols.append(cc - H + ORIGIN)
            charges.append(Q[i][rr, cc])
        vt = h5py.vlen_dtype(np.float32)
        with h5py.File(f"{out}/multi/{split}/zp_{chunk:03d}.h5", "w") as f:
            f["cluster_id"] = chunk * 10_000_000 + idx.astype(np.int64)
            f["cluster_multiplicity"] = k.astype(np.int64)
            f["cluster_bec"] = d["bec"][idx].astype(np.int32)
            f["cluster_layer"] = d["layer"][idx].astype(np.int32)
            f["cluster_weighted_phi_index"] = np.full(m, ORIGIN, np.int32)
            f["cluster_weighted_eta_index"] = np.full(m, ORIGIN, np.int32)
            f["cluster_charge_matrix"] = Q[:, H - 3 : H + 4, H - 3 : H + 4].reshape(m, 49)
            f["cluster_pitch_vector"] = d["pity"][idx, H - 3 : H + 4].astype(np.float32)
            f["cluster_pitch_vector_x"] = d["pitx"][idx, H - 3 : H + 4].astype(np.float32)
            per = lambda a: vlen([a[i, : k[i]] for i in range(m)])  # noqa: E731
            rep = lambda v: np.repeat(np.asarray(v, np.float32)[:, None], 3, 1)  # noqa: E731
            for name, a in (
                ("index_x", px), ("index_y", py),
                ("phi", rep(np.arctan(d["tanphi"][idx]))), ("theta", rep(np.arctan(d["tantheta"][idx]))),
                ("p", rep(np.full(m, 5000.0))), ("barcode", rep(np.ones(m))), ("pdgid", rep(np.full(m, 211.0))),
                ("edep", rep(np.zeros(m))),
            ):
                f.create_dataset(f"particle_{name}", data=per(a), dtype=vt)
            for name, a in (("phi_index", rows), ("eta_index", cols), ("charge", charges)):
                f.create_dataset(f"pixel_{name}", data=vlen(a), dtype=vt)
            f["eval_cls"] = d["cls"][idx].astype(np.int8)
            f["eval_npart"] = d["npart"][idx].astype(np.int16)
            f["eval_qtot"] = d["qtot"][idx].astype(np.float32)
            f["eval_thick"] = d["thick"][idx].astype(np.float32)
            f["eval_tan"] = np.stack([d["tanphi"][idx], d["tantheta"][idx]], 1).astype(np.float32)
    print(path, flush=True)
np.savez(f"{out}/eta.npz", cluster_id=np.concatenate(ids_all), eta=np.concatenate(eta_all),
         r=np.concatenate(r_all), z=np.concatenate(z_all), qtot=np.concatenate(q_all))
