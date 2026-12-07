#!/usr/bin/env python3
"""Number network per region, metrics as the 2026-12-02 study.

Test clusters with charge >= 15 ke (the calibrator's NN threshold): single-particle
(classes 0 clean, 1 delta, 2 other) and multi-particle (2, 3+). Score = 1 - P(1).
- AUC of 1 vs >= 2 particles;
- split fractions at the threshold that splits 2% of clean single clusters (set on all regions
  together, as a single working point in reconstruction would be).
Models: pixsplit number ONNX (schema 2: path lengths, raw electrons) and deployed
nn-01-01-01 number.onnx (angles). Regions: (bec, layer) and |eta| bins.

usage: evaluate_number.py <data dir> --number model_athena.onnx --out number.json
"""
import argparse
import glob
import json

import h5py
import numpy as np

from validate import DEPLOYED, ETA_BINS, run_onnx

DEPLOYED_NUMBER = DEPLOYED.replace("pos1", "number")


def load(dirs):
    keys = ["cluster_id", "cluster_charge_matrix", "cluster_pitch_vector", "cluster_pitch_vector_x", "cluster_layer",
            "cluster_bec", "eval_cls", "eval_thick", "eval_tan"]
    parts = []
    for path in sorted(p for d in dirs for p in glob.glob(f"{d}/*.h5")):
        with h5py.File(path) as f:
            p = {k: f[k][:] for k in keys}
            p["npart"] = f["eval_npart"][:] if "eval_npart" in f else np.ones(len(p["cluster_id"]), np.int16)
            parts.append(p)
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def inputs(d, pathlen):
    n = len(d["cluster_id"])
    x = np.zeros((n, 67), np.float32)
    x[:, :49] = d["cluster_charge_matrix"]
    x[:, 49:56] = d["cluster_pitch_vector"]
    x[:, 56:63] = d["cluster_pitch_vector_x"]
    x[:, 63], x[:, 64] = d["cluster_layer"], d["cluster_bec"]
    if pathlen:
        x[:, 65] = d["eval_thick"] * d["eval_tan"][:, 0] / d["cluster_pitch_vector_x"][:, 3]
        x[:, 66] = d["eval_thick"] * d["eval_tan"][:, 1] / d["cluster_pitch_vector"][:, 3]
    else:
        x[:, 65], x[:, 66] = np.arctan(d["eval_tan"][:, 0]), np.arctan(d["eval_tan"][:, 1])
    return x


def auc(score, pos):
    o = np.argsort(score)
    rank = np.empty(len(o))
    rank[o] = np.arange(1, len(o) + 1)
    n1, n0 = pos.sum(), (~pos).sum()
    return float((rank[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("--number")
    ap.add_argument("--out", default="number.json")
    ap.add_argument("--scores", help="npz with per-cluster scores (for the report)")
    a = ap.parse_args()
    d = load([f"{a.data}/test", f"{a.data}/multi/test"])
    eta = np.load(f"{a.data}/eta.npz")
    order = {c: k for k, c in enumerate(eta["cluster_id"])}
    idx = np.array([order[c] for c in d["cluster_id"]])
    abseta, qtot = np.abs(eta["eta"][idx]), eta["qtot"][idx]
    keep = qtot >= 15000
    mult = np.where(d["eval_cls"] == 3, np.clip(d["npart"], 2, 3), 1)
    kind = np.select([d["eval_cls"] == 0, d["eval_cls"] == 1, mult == 2, mult == 3], ["clean", "delta", "2", "3+"], "other")

    models = {"deployed": run_onnx(DEPLOYED_NUMBER, inputs(d, False))}
    if a.number:
        models["pixsplit"] = run_onnx(a.number, inputs(d, True))
    regions = {"all": keep}
    for b, l in sorted({(int(b), int(l)) for b, l in zip(abs(d["cluster_bec"]), d["cluster_layer"])}):
        regions[f"{'barrel' if b == 0 else 'endcap'} L{l}"] = keep & (abs(d["cluster_bec"]) == b) & (d["cluster_layer"] == l)
    for lo, hi in zip(ETA_BINS[:-1], ETA_BINS[1:]):
        regions[f"|eta| {lo}-{hi}"] = keep & (abseta >= lo) & (abseta < hi)

    res = {}
    for name, prob in models.items():
        score = 1 - prob[:, 0]
        thr = np.quantile(score[keep & (kind == "clean")], 0.98)
        split = score > thr
        res[name] = {"threshold": float(thr)}
        for rname, sel in regions.items():
            entry = {"n single": int((sel & (mult == 1)).sum()), "n multi": int((sel & (mult > 1)).sum()),
                     "auc": auc(score[sel], mult[sel] > 1)}
            for k in ("clean", "delta", "2", "3+"):
                s = sel & (kind == k)
                entry[f"split {k} %"] = float(split[s].mean() * 100) if s.any() else float("nan")
            res[name][rname] = entry
    if a.scores:
        np.savez_compressed(a.scores, cluster_id=d["cluster_id"], kind=kind, qtot=qtot, mult=mult,
                            **{f"score_{k}": (1 - p[:, 0]).astype(np.float32) for k, p in models.items()},
                            **{f"threshold_{k}": res[k]["threshold"] for k in models})
    with open(a.out, "w") as f:
        json.dump(res, f, indent=1)
    for name in res:
        e = res[name]["all"]
        print(name, {k: round(v, 3) if isinstance(v, float) else v for k, v in e.items()})
