#!/usr/bin/env python3
"""Training curves from loss_curves.py: loss per epoch on the training subset and the validation
set, one panel per run; the selected epoch is marked.

usage: plot_curves.py <curves dir> <out dir>   (writes <out>/training_curves.{svg,pdf})
"""
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK = "#3a3a3a"  # becomes currentColor in the SVG
TRAIN, VAL = "#257de0", "#f47230"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none", "font.family": "sans-serif", "axes.grid": True, "grid.color": "#cccccc",
                     "grid.linewidth": 0.5, "lines.linewidth": 2, "legend.frameon": False})

# (file, title, selected epoch or None, log y)
PANELS = [
    ("pos1_full", "pos1, 3.8M / epoch", 24, False),
    ("pos1", "pos1, 1M / epoch", None, False),
    ("pos2", "pos2, 24k / epoch", 17, True),
    ("pos3", "pos3, 7k / epoch", 21, True),
    ("number_full", "number, 3.9M / epoch (all singles)", 13, False),
    ("number", "number, 400k / epoch (singles 10%)", None, False),
    ("number100", "number, 400k / epoch × 100 (singles 10%)", None, False),
    ("analogue_full", "analogue, Gaussian, 3.7M clean", None, False),
    ("analogue_huber", "analogue, Huber, 3.7M clean", 4, False),
    ("analogue_laplace", "analogue, Laplace, 3.7M clean", None, False),
]

src, out = Path(sys.argv[1]), Path(sys.argv[2])
fig, axes = plt.subplots(4, 3, figsize=(10, 10.5))
for ax, (name, title, sel, logy) in zip(axes.flat, PANELS):
    d = json.loads((src / f"{name}.json").read_text())
    ep = sorted(int(k) for k in d["epochs"])
    for key, col, lab in (("train", TRAIN, f"training subset ({d['n']['train']:,})"), ("val", VAL, f"validation ({d['n']['val']:,})")):
        y = [d["epochs"][str(e)][key] for e in ep]
        ax.plot(ep, y, color=col, lw=1.6, marker="o" if len(ep) <= 30 else None, ms=2.5, label=lab)
        if sel is not None:
            ax.plot([sel], [d["epochs"][str(sel)][key]], "o", ms=7, mfc="none", mec=INK, mew=1.2)
    if logy:
        ax.set_yscale("log")
    elif name.startswith("pos1"):
        ax.set_ylim(-0.45, 0.15)
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("epoch")
    ax.set_ylabel("loss")
for ax in axes.flat[len(PANELS):]:
    ax.axis("off")
h, lab = axes.flat[0].get_legend_handles_labels()
axes.flat[-1].legend([h[0], h[1], plt.Line2D([], [], ls="", marker="o", ms=7, mfc="none", mec=INK)],
                     ["training subset (in-sample)", "validation set", "selected epoch"], loc="center")
fig.tight_layout()
fig.savefig(out / "training_curves.pdf", bbox_inches="tight")
fig.savefig(out / "training_curves.svg", bbox_inches="tight", transparent=True)
svg = (out / "training_curves.svg").read_text()
svg = svg.replace(INK, "currentColor").replace("stroke: #cccccc", "stroke: currentColor; stroke-opacity: 0.15")
svg = re.sub(r"<svg ", '<svg style="color:inherit;max-width:100%;height:auto" ', svg, count=1)
(out / "training_curves.svg").write_text(svg)
print(out / "training_curves.svg")
