#!/usr/bin/env python3
"""Evaluate the pixsplit validation runs on the converted Z' test clusters.

Metrics as the 2026-12-02 study (single_net.py): core width (1.4826 x MAD) of the
residual in um on clean single-particle test clusters (class 0), x / y, plus the
2-pixel and long-cluster subsets. Methods:
- pos1: the exported model_athena.onnx (Athena input packing, charges in electrons,
  path lengths thickness * tan / centre pitch), so the export is tested too;
- analogue (pixsplit): AnalogueCalibration checkpoint through PixelClusterDataset;
- analogue (Athena): the position Athena computed with the production constants.

usage: evaluate.py <test dir> [--onnx model_athena.onnx] [--analogue ckpt] [--out results.json]
"""
import argparse
import glob
import json
from pathlib import Path

import h5py
import numpy as np


def core(r):
    r = r[np.isfinite(r)]
    return float(1.4826 * np.median(np.abs(r - np.median(r))))


def load(test_dir):
    keys = ["cluster_id", "cluster_charge_matrix", "cluster_pitch_vector", "cluster_pitch_vector_x", "cluster_layer",
            "cluster_bec", "eval_cls", "eval_label", "eval_athena_analogue", "eval_pitch", "eval_thick", "eval_tan",
            "eval_size"]
    parts = []
    for path in sorted(glob.glob(f"{test_dir}/*.h5")):
        with h5py.File(path) as f:
            parts.append({k: f[k][:] for k in keys})
    return {k: np.concatenate([p[k] for p in parts]) for k in keys}


def metrics(d, pred, sel):
    """pred: (n, 2) in index units, label frame."""
    um = d["eval_pitch"] * 1000
    r = (pred - d["eval_label"]) * um
    size = d["eval_size"]
    small = (size <= 7).all(1)
    return {
        "clean": [core(r[sel, 0]), core(r[sel, 1])],
        "clean <=7x7": [core(r[sel & small, 0]), core(r[sel & small, 1])],
        "nphi2 x": core(r[sel & (size[:, 0] == 2), 0]),
        "neta2 y": core(r[sel & (size[:, 1] == 2), 1]),
        "neta>=5 y": core(r[sel & (size[:, 1] >= 5), 1]),
        "n": int(sel.sum()),
    }


def onnx_pos1(d, path):
    import onnxruntime as ort

    n = len(d["cluster_id"])
    x = np.zeros((n, 67), np.float32)
    x[:, :49] = d["cluster_charge_matrix"]
    x[:, 49:56] = d["cluster_pitch_vector"]
    x[:, 56:63] = d["cluster_pitch_vector_x"]
    x[:, 63], x[:, 64] = d["cluster_layer"], d["cluster_bec"]
    x[:, 65] = d["eval_thick"] * d["eval_tan"][:, 0] / d["cluster_pitch_vector_x"][:, 3]
    x[:, 66] = d["eval_thick"] * d["eval_tan"][:, 1] / d["cluster_pitch_vector"][:, 3]
    so = ort.SessionOptions()
    so.intra_op_num_threads = 4
    s = ort.InferenceSession(str(path), so)
    meta = s.get_modelmeta().custom_metadata_map
    name = s.get_inputs()[0].name
    out = np.concatenate([s.run(None, {name: x[i : i + 65536]})[0] for i in range(0, n, 65536)])
    return out[:, 1:3], {k: v for k, v in meta.items() if k.startswith("pixelnn")}


def pixsplit_analogue(d, ckpt, test_dir):
    import torch

    from pixsplit.data.data import PixelClusterCollator, PixelClusterDataset
    from pixsplit.utils.checkpoint_io import load_lightning_wrapper

    ckpt = Path(ckpt)
    model = load_lightning_wrapper(ckpt, ckpt.parents[1] / "config.yaml").model.eval()
    fields = sorted({f.replace("cluster_", "") for f in model.input_fields})
    dset = PixelClusterDataset(dirpath=test_dir, inputs={"cluster": fields}, targets={"particle": ["position"]},
                               num_clusters=len(d["cluster_id"]), cluster_multiplicities=[1], cluster_max_multiplicity=1,
                               particle_max_x=3.5, particle_max_y=3.5, preload=True, seed=1,
                               cluster_layers=list(range(16)), cluster_multiplicity_subsample_frac={1: 1.0})
    collate = PixelClusterCollator(dset.inputs, dset.targets, 1)
    ids, preds = [], []
    batch = []
    with torch.no_grad():
        for i in range(len(dset) + 1):
            try:
                batch.append(dset[i])
                if len(batch) < 65536:
                    continue
            except (StopIteration, IndexError):
                pass
            if batch:
                x, t = collate(batch)
                preds.append(model(x)["particle_position_means"][:, 0].numpy())
                ids.append(t["sample_id"].numpy())
                batch = []
    ids, preds = np.concatenate(ids), np.concatenate(preds)
    order = {c: k for k, c in enumerate(d["cluster_id"])}
    out = np.full((len(d["cluster_id"]), 2), np.nan, np.float32)
    out[[order[c] for c in ids]] = preds
    return out, model.constants()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("test_dir")
    p.add_argument("--onnx")
    p.add_argument("--analogue")
    p.add_argument("--out", default="results.json")
    args = p.parse_args()
    d = load(args.test_dir)
    clean = d["eval_cls"] == 0
    res = {"analogue (Athena)": metrics(d, d["eval_athena_analogue"], clean)}
    if args.onnx:
        pred, meta = onnx_pos1(d, args.onnx)
        res["pos1 (pixsplit, ONNX)"] = metrics(d, pred, clean)
        res["pos1 metadata"] = meta
    if args.analogue:
        pred, constants = pixsplit_analogue(d, args.analogue, args.test_dir)
        res["analogue (pixsplit)"] = metrics(d, pred, clean & np.isfinite(pred).all(1))
        res["analogue constants"] = {f"{b},{l}": c for (b, l), c in constants.items()}
    Path(args.out).write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        if "constants" not in k:
            print(k, json.dumps(v))
