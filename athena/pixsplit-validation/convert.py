#!/usr/bin/env python3
"""Convert the 2026-12-02 study rows (prep2/zp_*.npz) into pixsplit prepped h5.

Same clusters, labels and split as the study's single_net.py (pos1, LASUB=1):
single-particle clusters (cls 0/1/2) with truth inside the cluster, |tan phi| < 20,
|tan theta| < 50, |label| <= 3.5 px; labels = SiHit mid-plane truth - Lorentz shift
in index units relative to the centre cell; test = event % 5 == 0.

Per chunk: <out>/train/zp_<i>.h5 and <out>/test/zp_<i>.h5. Extra eval_* datasets
(class, Athena analogue position in the label frame, thickness, Lorentz shift) are
ignored by the dataset and used by evaluate.py.

usage: convert.py <prep2 dir> <out dir>
"""

import glob
import os
import sys

import h5py
import numpy as np

W, H, ORIGIN = 15, 7, 1000


def vlen(values):
    out = np.empty(len(values), dtype=object)
    out[:] = [np.asarray(v, np.float32) for v in values]
    return out


def write(path, d, idx, chunk):
    n = len(idx)
    g = {k: v[idx] for k, v in d.items()}
    la = -0.5 * g["hpd"] * g["tanla"] * g["thick"] / g["px"]  # shift in index units, calibrator convention
    lx = (g["tx"] - g["cx"]) / g["px"] - la
    ly = (g["ty"] - g["cy"]) / g["py"]
    ana = g["ana3"][:, 0]
    Q = g["Q"].astype(np.float32) * 1000.0  # electrons
    rows, cols, charges = [], [], []
    for i in range(n):
        r, c = np.nonzero(Q[i])
        rows.append(r - H + ORIGIN)
        cols.append(c - H + ORIGIN)
        charges.append(Q[i][r, c])
    vt = h5py.vlen_dtype(np.float32)
    with h5py.File(path, "w") as f:
        f["cluster_id"] = chunk * 10_000_000 + idx.astype(np.int64)
        f["cluster_multiplicity"] = np.ones(n, np.int64)
        f["cluster_bec"] = g["bec"].astype(np.int32)
        f["cluster_layer"] = g["layer"].astype(np.int32)
        f["cluster_weighted_phi_index"] = np.full(n, ORIGIN, np.int32)
        f["cluster_weighted_eta_index"] = np.full(n, ORIGIN, np.int32)
        f["cluster_charge_matrix"] = Q[:, H - 3 : H + 4, H - 3 : H + 4].reshape(n, 49)  # phi row major, as NNinput
        f["cluster_pitch_vector"] = g["pity"][:, H - 3 : H + 4].astype(np.float32)
        f["cluster_pitch_vector_x"] = g["pitx"][:, H - 3 : H + 4].astype(np.float32)
        one = lambda a: vlen([[v] for v in a])  # noqa: E731
        for k, a in (
            ("index_x", lx), ("index_y", ly),
            ("phi", np.arctan(g["tanphi"])), ("theta", np.arctan(g["tantheta"])),
            ("p", np.full(n, 5000.0)), ("barcode", np.ones(n)), ("pdgid", np.full(n, 211.0)), ("edep", np.zeros(n)),
        ):
            f.create_dataset(f"particle_{k}", data=one(a), dtype=vt)
        for k, a in (("phi_index", rows), ("eta_index", cols), ("charge", charges)):
            f.create_dataset(f"pixel_{k}", data=vlen(a), dtype=vt)
        f["eval_cls"] = g["cls"].astype(np.int8)
        f["eval_label"] = np.stack([lx, ly], 1).astype(np.float32)
        f["eval_athena_analogue"] = np.stack([(ana[:, 2] - g["cx"]) / g["px"] - la, (ana[:, 3] - g["cy"]) / g["py"]], 1)
        f["eval_pitch"] = np.stack([g["px"], g["py"]], 1).astype(np.float32)  # median pitch: the study's unit
        f["eval_thick"] = g["thick"].astype(np.float32)
        f["eval_tan"] = np.stack([g["tanphi"], g["tantheta"]], 1).astype(np.float32)
        f["eval_size"] = np.stack([g["nphi"], g["neta"]], 1).astype(np.int16)


def main():
    src, out = sys.argv[1], sys.argv[2]
    keys = ["event", "cls", "bec", "layer", "thick", "tanla", "hpd", "cx", "cy", "px", "py", "tx", "ty", "tanphi",
            "tantheta", "nphi", "neta", "Q", "pitx", "pity", "ana3"]
    for split in ("train", "test"):
        os.makedirs(f"{out}/{split}", exist_ok=True)
    counts = np.zeros(2, int)
    for path in sorted(glob.glob(f"{src}/zp_[0-9]*.npz"), key=lambda p: int(p.split("_")[-1][:-4])):
        chunk = int(path.split("_")[-1][:-4])
        z = np.load(path)
        d = {k: z[k] for k in keys}
        tx = (d["tx"] - d["cx"]) / d["px"]
        ty = (d["ty"] - d["cy"]) / d["py"]
        la = -0.5 * d["hpd"] * d["tanla"] * d["thick"] / d["px"]
        ok = (
            np.isin(d["cls"], [0, 1, 2])
            & (np.abs(tx) <= d["nphi"] / 2 + 2) & (np.abs(ty) <= d["neta"] / 2 + 2)
            & (np.abs(d["tanphi"]) < 20) & (np.abs(d["tantheta"]) < 50)
            & (np.abs(tx - la) <= 3.5) & (np.abs(ty) <= 3.5)
        )
        test = d["event"] % 5 == 0
        for k, (split, sel) in enumerate((("train", ok & ~test), ("test", ok & test))):
            idx = np.nonzero(sel)[0]
            write(f"{out}/{split}/zp_{chunk:03d}.h5", d, idx, chunk)
            counts[k] += len(idx)
        print(path, counts, flush=True)
    print("train / test clusters:", counts)


if __name__ == "__main__":
    main()
