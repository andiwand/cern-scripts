#!/usr/bin/env python3
"""Training curves from the saved checkpoints (the runs had no logger).

Loss of every epoch's checkpoint on a fixed subset of the training clusters (same selection and
subsampling as in training) and on the run's validation set, both in eval mode. Batches are read
once and reused for every checkpoint. Several runs continuing each other (e.g. pos1_full and its
resumption pos1_full_r) are merged by epoch, later runs first.

usage: PYTHONPATH=$PWD/pixsplit python -P loss_curves.py <out.json> <n_train> <run> [<run> ...]
"""
import glob
import json
import re
import sys
import tempfile

import torch
import yaml

torch.multiprocessing.set_sharing_strategy("file_system")  # the cached batches come from worker processes

from pixsplit.data.data import PixelClusterDataModule
from pixsplit.lightning_module import ModelWrapper
from pixsplit.utils.cli import PixsplitCLI



class EvalCLI(PixsplitCLI):
    """PixsplitCLI without a subcommand: only builds model and datamodule from a run config."""

    def before_instantiate_classes(self) -> None:
        pass


out, n_train, runs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
cfg = yaml.safe_load(open(glob.glob(f"runs/{runs[-1]}/*/config.yaml")[0]))
for key in ("ckpt_path", "verbose"):  # fit-only keys
    cfg.pop(key, None)
tmp = tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False)
yaml.safe_dump(cfg, tmp)
tmp.close()

ckpts = {}
for r in runs:
    for c in glob.glob(f"runs/{r}/*/epoch_*/*.ckpt"):
        ckpts[int(re.search(r"epoch=(\d+)", c).group(1))] = c

data = cfg["data"]
sets, model = {}, None
for name, d, n in [("train", data["train_dir"], n_train), ("val", data["val_dir"], data["num_val"])]:
    cli = EvalCLI(model_class=ModelWrapper, datamodule_class=PixelClusterDataModule, run=False,
                      args=["-c", tmp.name, f"--data.val_dir={d}", f"--data.num_val={n}", "--data.num_workers=4"], save_config_callback=None)
    cli.datamodule.setup("fit")
    sets[name] = list(cli.datamodule.val_dataloader())
    model = cli.model


def size(batch):
    return len(next(iter(batch[1].values())))


res = {"runs": runs, "n": {k: sum(size(b) for b in v) for k, v in sets.items()}, "epochs": {}}
for ep in sorted(ckpts):
    model.load_state_dict(torch.load(ckpts[ep], weights_only=False, map_location="cpu")["state_dict"])
    model.eval()
    row = {}
    with torch.no_grad():
        for name, batches in sets.items():
            tot = cnt = 0.0
            for batch in batches:
                _, _, losses, _ = model.shared_step(batch)
                tot += float(sum(losses.values())) * size(batch)
                cnt += size(batch)
            row[name] = tot / cnt
    res["epochs"][ep] = row
    print(runs[-1], ep, {k: round(v, 4) for k, v in row.items()}, flush=True)
json.dump(res, open(out, "w"), indent=1)
