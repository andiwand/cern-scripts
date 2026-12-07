#!/usr/bin/env python3
"""Per-ring histograms for the interactive report.

Inputs: <data>/test/*.h5 (cluster order of validate.py), <validation>/rows.npz,
<data>/rings.npz, number_scores.npz. Output: report_data.json with
- rings: bec, layer, etamod, |z| and r extent, mean |eta|, clean-cluster count;
- position (clean single-particle clusters): per ring, method, direction a residual
  histogram (1 um bins in +-30 um, plus under/overflow) and a pull histogram with the
  method's own error (broad for digital/centroid; 0.2 bins in +-6, plus under/overflow);
  per ring, method, error model, direction sum of pull^2 and count for |pull| < 10;
- number (charge >= 15 ke): per ring, model, kind a histogram of 1 - P(1) in NB bins whose
  edges are quantiles of all scores plus the 2% threshold; number_split[model] = index of
  the first bin above the threshold.
Arrays are gzip + base64 (uint16 counts, float32 sums), row-major in the order given.

usage: report_data.py <data dir> <validation dir> <number_scores.npz> <out.json>
"""
import base64
import glob
import gzip
import json
import sys

import h5py
import numpy as np

data, val, scores_path, out = sys.argv[1:5]
METHODS = ["digital", "centroid", "analogue Athena", "analogue pixsplit", "pos1 pixsplit", "pos1 deployed"]
ERRORS = ["pitch/sqrt12", "broad", "own"]
RES = (-30.0, 30.0, 60)
PULL = (-6.0, 6.0, 60)
KINDS = ["clean", "delta", "other", "2", "3+"]  # "other": single particle, neither clean nor delta


def blob(a):
    if a.dtype.kind == "u":
        assert a.max() < 65536
        a = a.astype(np.uint16)
    else:
        a = a.astype(np.float32)
    return base64.b64encode(gzip.compress(np.ascontiguousarray(a).tobytes(), 9)).decode()


def hist(values, groups, ngroups, lo, hi, nbins):
    """Counts per group: bin 0 underflow, 1..nbins, nbins + 1 overflow."""
    b = np.clip(np.floor((values - lo) / (hi - lo) * nbins).astype(np.int64) + 1, 0, nbins + 1)
    ok = np.isfinite(values)
    return np.bincount(groups[ok] * (nbins + 2) + b[ok], minlength=ngroups * (nbins + 2)).reshape(ngroups, nbins + 2)


rings = np.load(f"{data}/rings.npz")
ring_of = dict(zip(rings["cluster_id"].tolist(), rings["ring"].tolist()))
nring = len(rings["table"])

ids = np.concatenate([h5py.File(p)["cluster_id"][:] for p in sorted(glob.glob(f"{data}/test/*.h5"))])
rows = np.load(f"{val}/rows.npz")
assert len(ids) == len(rows["cls"])
clean = rows["cls"] == 0
ring = np.array([ring_of[c] for c in ids])[clean]

res = np.zeros((nring, len(METHODS), 2, RES[2] + 2), np.uint32)
pull = np.zeros((nring, len(METHODS), 2, PULL[2] + 2), np.uint32)
p2 = np.zeros((nring, len(METHODS), len(ERRORS), 2, 2), np.float64)  # sum p^2, count
best = []
for m, name in enumerate(METHODS):
    own = f"{name}|pull own" in rows.files
    best.append("own" if own else "broad")
    for k in range(2):
        res[:, m, k] = hist(rows[f"{name}|res"][clean, k], ring, nring, *RES)
        pull[:, m, k] = hist(rows[f"{name}|pull {best[-1]}"][clean, k], ring, nring, *PULL)
        for e, err in enumerate(ERRORS):
            key = f"{name}|pull {err}"
            if key not in rows.files:
                continue
            p = rows[key][clean, k]
            ok = np.isfinite(p) & (np.abs(p) < 10)
            p2[:, m, e, k, 0] = np.bincount(ring[ok], weights=p[ok] ** 2, minlength=nring)
            p2[:, m, e, k, 1] = np.bincount(ring[ok], minlength=nring)

sc = np.load(scores_path)
models = [k[6:] for k in sc.files if k.startswith("score_")]
keep = sc["qtot"] >= 15000
nring_num = np.array([ring_of[c] for c in sc["cluster_id"]])
NB = 100
split_bin = {}
num = np.zeros((nring, len(models), len(KINDS), NB), np.uint32)
for j, model in enumerate(models):
    s = sc[f"score_{model}"]
    thr = float(sc[f"threshold_{model}"])
    inner = np.quantile(s[keep], np.linspace(0, 1, NB)[1:-1])
    inner[np.argmin(np.abs(inner - thr))] = thr  # threshold is a bin edge
    inner = np.sort(inner)
    b = np.searchsorted(inner, s, side="right")  # bin k: inner[k-1] <= s < inner[k]
    split_bin[model] = int(np.searchsorted(inner, thr, side="right"))  # bins >= this: s > thr (up to ties)
    for i, kind in enumerate(KINDS):
        sel = keep & (sc["kind"] == kind)
        num[:, j, i] = np.bincount(nring_num[sel] * NB + b[sel], minlength=nring * NB).reshape(nring, NB)

t, x = rings["table"], rings["extent"]
doc = {
    "methods": METHODS, "best_error": best, "errors": ERRORS, "res_bins": RES, "pull_bins": PULL,
    "kinds": KINDS, "number_models": models, "number_bins": NB, "number_split": split_bin,
    "rings": [{"bec": int(a), "layer": int(b), "etamod": int(c), "z": [float(x[i, 0]), float(x[i, 1])],
               "r": [float(x[i, 2]), float(x[i, 3])], "eta": float(x[i, 4]), "n": int((ring == i).sum())}
              for i, (a, b, c) in enumerate(t)],
    "res": blob(res), "pull": blob(pull), "pull2": blob(p2), "number": blob(num),
}
with open(out, "w") as f:
    json.dump(doc, f)
print("rings", nring, "clean", int(clean.sum()), "bytes", len(json.dumps(doc)))
