#!/usr/bin/env python3
"""Position validation on the converted Z' test clusters: residuals and pulls per method,
error model and region.

Positions (all in the label frame: index units relative to the centre cell, truth minus
Lorentz shift):
- digital: bounding-box centre;  centroid: charge-weighted centre;
- analogue Athena: position Athena computed with the production constants (study dump);
- analogue pixsplit: AnalogueCalibration fitted with pixsplit on clean training clusters;
- pos1 pixsplit: exported model_athena.onnx (path lengths, schema 2);
- pos1 deployed: nn-01-01-01 pos1.onnx from cvmfs (angles).
Errors: pitch/sqrt(12), broad = cluster size * pitch/sqrt(12), and the method's own error
where it has one (analogue: constants sigma; networks: 1/sqrt(precision)).

Writes <out>/rows.npz (per-cluster residuals, errors, region) and <out>/summary.json
(core width and pull widths per method, error model, bec/layer and |eta| bin).

usage: validate.py <data dir> <prep2 dir> --pos1 model_athena.onnx --analogue ckpt --out dir
"""
import argparse
import glob
import json
from pathlib import Path

import h5py
import numpy as np

SQRT12 = np.sqrt(12.0)
DEPLOYED = "/cvmfs/atlas.cern.ch/repo/sw/database/GroupData/ITkPixelClusterization/nn-01-01-01/pos1.onnx"
ETA_BINS = [0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.3]


def core(r):
    r = r[np.isfinite(r)]
    return float(1.4826 * np.median(np.abs(r - np.median(r)))) if len(r) else float("nan")


def load(test_dir):
    keys = ["cluster_id", "cluster_charge_matrix", "cluster_pitch_vector", "cluster_pitch_vector_x", "cluster_layer",
            "cluster_bec", "eval_cls", "eval_label", "eval_athena_analogue", "eval_pitch", "eval_thick", "eval_tan",
            "eval_size"]
    parts = []
    for path in sorted(glob.glob(f"{test_dir}/*.h5")):
        with h5py.File(path) as f:
            p = {k: f[k][:] for k in keys}
            q, ip, ie = f["pixel_charge"][:], f["pixel_phi_index"][:], f["pixel_eta_index"][:]
            box = np.stack([[(a.min() + a.max()) / 2 - 1000 for a in ip], [(a.min() + a.max()) / 2 - 1000 for a in ie]], 1)
            cen = np.stack([[np.average(a, weights=w) - 1000 for a, w in zip(ip, q)],
                            [np.average(a, weights=w) - 1000 for a, w in zip(ie, q)]], 1)
            p["box"], p["centroid"] = box.astype(np.float32), cen.astype(np.float32)
            parts.append(p)
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def athena_sigma(d, prep2):
    """Athena analogue errors (mm) from the study rows, in index units."""
    out = np.full((len(d["cluster_id"]), 2), np.nan, np.float32)
    chunk, row = d["cluster_id"] // 10_000_000, d["cluster_id"] % 10_000_000
    for c in np.unique(chunk):
        ana = np.load(f"{prep2}/zp_{c}.npz")["ana3"][:, 0]
        sel = chunk == c
        out[sel] = ana[row[sel], 4:6] / d["eval_pitch"][sel]
    return out


def run_onnx(path, x):
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = 4
    s = ort.InferenceSession(str(path), so)
    name = s.get_inputs()[0].name
    return np.concatenate([s.run(None, {name: x[i : i + 65536]})[0] for i in range(0, len(x), 65536)])


def nn_inputs(d, pathlen):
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


def nn(path, d, pathlen):
    o = run_onnx(path, nn_inputs(d, pathlen))
    return o[:, 1:3], 1 / np.sqrt(np.maximum(o[:, 3:5], 1e-12))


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
    ids, pos, err, batch = [], [], [], []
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
                out = model(x)
                pos.append(out["particle_position_means"][:, 0].numpy())
                err.append(out["particle_position_errs"][:, 0].numpy())
                ids.append(t["sample_id"].numpy())
                batch = []
    order = {c: k for k, c in enumerate(d["cluster_id"])}
    rows = np.array([order[c] for c in np.concatenate(ids)])
    p = np.full((len(order), 2), np.nan, np.float32)
    e = np.full((len(order), 2), np.nan, np.float32)
    p[rows], e[rows] = np.concatenate(pos), np.concatenate(err)
    return p, e


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("prep2")
    ap.add_argument("--pos1")
    ap.add_argument("--analogue")
    ap.add_argument("--out", default="validation")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    d = load(f"{a.data}/test")
    eta = np.load(f"{a.data}/eta.npz")
    order = {c: k for k, c in enumerate(eta["cluster_id"])}
    abseta = np.abs(eta["eta"][[order[c] for c in d["cluster_id"]]])

    size = d["eval_size"].astype(np.float32)
    errors = {"pitch/sqrt12": np.full_like(size, 1 / SQRT12), "broad": size / SQRT12}
    methods = {"digital": (d["box"], None), "centroid": (d["centroid"], None),
               "analogue Athena": (d["eval_athena_analogue"], athena_sigma(d, a.prep2))}
    if a.analogue:
        methods["analogue pixsplit"] = pixsplit_analogue(d, a.analogue, f"{a.data}/test")
    if a.pos1:
        methods["pos1 pixsplit"] = nn(a.pos1, d, pathlen=True)
    methods["pos1 deployed"] = nn(DEPLOYED, d, pathlen=False)

    um = d["eval_pitch"] * 1000
    clean = d["eval_cls"] == 0
    regions = {"all": clean}
    for b, l in sorted({(int(b), int(l)) for b, l in zip(abs(d["cluster_bec"]), d["cluster_layer"])}):
        regions[f"{'barrel' if b == 0 else 'endcap'} L{l}"] = clean & (abs(d["cluster_bec"]) == b) & (d["cluster_layer"] == l)
    for lo, hi in zip(ETA_BINS[:-1], ETA_BINS[1:]):
        regions[f"|eta| {lo}-{hi}"] = clean & (abseta >= lo) & (abseta < hi)

    summary, rows = {}, {"abseta": abseta, "bec": d["cluster_bec"], "layer": d["cluster_layer"], "cls": d["eval_cls"],
                         "size": d["eval_size"], "pitch": d["eval_pitch"]}
    for name, (pos, own) in methods.items():
        res = pos - d["eval_label"]
        rows[f"{name}|res"] = (res * um).astype(np.float32)
        errs = {**errors, **({"own": own} if own is not None else {})}
        for ename, err in errs.items():
            rows[f"{name}|pull {ename}"] = (res / err).astype(np.float32)
        for rname, sel in regions.items():
            entry = {"n": int(sel.sum())}
            for k, ax in enumerate("xy"):
                entry[f"core {ax} [um]"] = core(res[sel, k] * um[sel, k])
                for ename, err in errs.items():
                    pull = res[sel, k] / err[sel, k]
                    entry[f"pull core {ax} ({ename})"] = core(pull)
                    p = pull[np.isfinite(pull) & (np.abs(pull) < 10)]
                    entry[f"pull rms {ax} ({ename})"] = float(np.sqrt(np.mean(p**2))) if len(p) else float("nan")
            summary.setdefault(name, {})[rname] = entry
    np.savez_compressed(out / "rows.npz", **rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    for name in summary:
        e = summary[name]["all"]
        print(f"{name:18s} core {e['core x [um]']:.2f} / {e['core y [um]']:.2f} um", flush=True)
