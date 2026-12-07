#!/usr/bin/env python3
"""Copy the clean single-particle clusters (eval_cls == 0) of every h5 file in <src> to <dst>.
usage: clean_subset.py <src dir> <dst dir>"""
import glob
import os
import sys

import h5py
import numpy as np

src, dst = sys.argv[1:3]
os.makedirs(dst, exist_ok=True)
total = 0
for path in sorted(glob.glob(f"{src}/*.h5")):
    with h5py.File(path) as f, h5py.File(f"{dst}/{os.path.basename(path)}", "w") as g:
        keep = np.nonzero(f["eval_cls"][:] == 0)[0]
        for k in f:
            g.create_dataset(k, data=f[k][:][keep], dtype=f[k].dtype)
        total += len(keep)
print("clean clusters:", total)
