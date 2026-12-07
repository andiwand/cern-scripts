#!/usr/bin/env python3
"""Plots of validate.py output: residuals, pulls, core width and pull width per region.

usage: plot.py <validation dir>   (writes <dir>/*.svg and *.pdf)
"""
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
METHODS = ["digital", "centroid", "analogue Athena", "analogue pixsplit", "pos1 pixsplit", "pos1 deployed"]
INK = "#3a3a3a"  # becomes currentColor in the SVG, so text and axes follow the page theme
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK,
                     "ytick.color": INK, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none", "font.family": "sans-serif", "axes.grid": True, "grid.color": "#cccccc",
                     "grid.linewidth": 0.5, "lines.linewidth": 2, "legend.frameon": False})

out = Path(sys.argv[1])
rows = np.load(out / "rows.npz")
summary = json.loads((out / "summary.json").read_text())
methods = [m for m in METHODS if m in summary]
color = {m: COLORS[i] for i, m in enumerate(METHODS)}
clean = rows["cls"] == 0


def save(fig, name):
    """PDF, and SVG with real text, transparent background and theme-following ink."""
    fig.tight_layout()
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{name}.svg", bbox_inches="tight", transparent=True)
    svg = (out / f"{name}.svg").read_text()
    svg = svg.replace(INK, "currentColor").replace("stroke: #cccccc", "stroke: currentColor; stroke-opacity: 0.15")
    svg = re.sub(r"<svg ", '<svg style="color:inherit;max-width:100%;height:auto" ', svg, count=1)
    (out / f"{name}.svg").write_text(svg)
    plt.close(fig)


PLAIN = FuncFormatter(lambda v, _: f"{v:g}")  # log-axis labels as plain text, not mathtext


def best_error(m):
    return "own" if f"{m}|pull own" in rows.files else "broad"


# residuals
fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
bins = np.linspace(-40, 40, 161)
for k, ax in enumerate(axes):
    for m in methods:
        r = rows[f"{m}|res"][clean, k]
        width = summary[m]["all"]["core " + "xy"[k] + " [um]"]
        ax.hist(r, bins=bins, histtype="step", lw=1.6, color=color[m], density=True, label=f"{m} ({width:.2f} µm)")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(PLAIN)
    ax.set_xlabel(f"residual {'x (φ)' if k == 0 else 'y (η)'} [µm]")
    ax.set_ylabel("clusters (normalised)")
    ax.legend(fontsize=7, title="core width", title_fontsize=7)
save(fig, "residuals")

# pulls with each method's error model
fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
bins = np.linspace(-6, 6, 121)
g = np.exp(-0.5 * ((bins[1:] + bins[:-1]) / 2) ** 2) / np.sqrt(2 * np.pi)
for k, ax in enumerate(axes):
    ax.plot((bins[1:] + bins[:-1]) / 2, g, color=INK, lw=1.2, ls="--", label="N(0, 1)")
    for m in methods:
        e = best_error(m)
        p = rows[f"{m}|pull {e}"][clean, k]
        rms = summary[m]["all"][f"pull rms {'xy'[k]} ({e})"]
        ax.hist(p, bins=bins, histtype="step", lw=1.6, color=color[m], density=True, label=f"{m}, {e} (rms {rms:.2f})")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(PLAIN)
    ax.set_ylim(1e-4, 300)  # headroom for the legend above the peaks
    ax.set_xlabel(f"pull {'x (φ)' if k == 0 else 'y (η)'}")
    ax.set_ylabel("clusters (normalised)")
    ax.legend(fontsize=7, loc="upper left", handlelength=1.2, borderaxespad=0.2)
save(fig, "pulls")

# core width and pull rms per region
eta_regions = [r for r in summary[methods[0]] if r.startswith("|eta|")]
layer_regions = [r for r in summary[methods[0]] if r.startswith(("barrel", "endcap"))]
for kind, regions in (("eta", eta_regions), ("layer", layer_regions)):
    labels = [r.replace("|eta| ", "") for r in regions]
    for quantity in ("core", "pull"):
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharex=True)
        for k, ax in enumerate(axes):
            ax_name = "xy"[k]
            for m in methods:
                if quantity == "core":
                    v = [summary[m][r][f"core {ax_name} [um]"] for r in regions]
                else:
                    v = [summary[m][r][f"pull rms {ax_name} ({best_error(m)})"] for r in regions]
                ax.plot(range(len(regions)), v, marker="o", ms=4, color=color[m], label=m)
            if quantity == "pull":
                ax.axhline(1, color=INK, lw=1, ls="--")
                ax.set_yscale("log")
                ax.yaxis.set_major_formatter(PLAIN)
                ax.yaxis.set_minor_formatter(PLAIN)
            ax.set_xticks(range(len(regions)), labels, rotation=45 if kind == "layer" else 0, ha="right" if kind == "layer" else "center")
            ax.set_xlabel("|η|" if kind == "eta" else "")
            ax.set_ylabel(f"{'core width' if quantity == 'core' else 'pull rms (|pull| < 10)'} {ax_name} {'[µm]' if quantity == 'core' else ''}")
        axes[0].legend(fontsize=7)
        save(fig, f"{quantity}_vs_{kind}")
print("plots in", out)
