#!/usr/bin/env python3
"""SVG of the dense-core gap by cause (gap.json from ckfdiag.py): waterfall from the ACTS efficiency, one step per
cause (largest first), segments by where ACTS lost the candidate, legacy as a reference line; same two flavours as
figures.py (fixed colours / CSS variables).

usage: gapfig.py gap.json <out dir>   ->  <out dir>/gap.svg, adds "gap" to <out dir>/inline.json
"""
import json
import os
import sys
from html import escape as esc

HEX = {"s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s4": "#f2a600", "s5": "#ee7fac", "s6": "#008a17",
       "s7": "#6a4ce2", "ink": "#191919", "muted": "#666666", "grid": "#e6e6e6", "surface": "#ffffff"}
CAUSES = [("strip seed with a foreign space point", "Strip seed with a foreign space point"),
          ("pixel seed with a foreign cluster", "Pixel seed with a foreign cluster"),
          ("no matched seed", "No matched seed"),
          ("pure seed", "Pure seed")]
CLASSES = [("failed selection", "s2", "failed track selection"), ("shared-hit cut", "s1", "shared-hit cut"),
           ("stored", "s3", "stored, matched elsewhere"), ("dropped by branch stopper", "s4", "dropped by branch stopper"),
           ("duplicate seed", "s7", "seed skipped as duplicate"), ("-", "s5", "no matched seed")]
W, ML, MR, MT, ROW, BAR = 860, 290, 110, 84, 44, 24
X0, X1 = 65.0, 90.0


def svg(g, inline):
    c = (lambda s: f"var(--{s})") if inline else (lambda s: HEX[s])
    px = lambda v: ML + (v - X0) / (X1 - X0) * (W - ML - MR)  # noqa: E731
    nrow = len(CAUSES) + 1
    yb = MT + ROW * nrow
    H = yb + 64
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" font-family="system-ui,sans-serif" font-size="13" xmlns="http://www.w3.org/2000/svg">',
         "<title>From ACTS to legacy: core particles legacy finds and ACTS loses, by cause</title>",
         f'<text x="{ML}" y="18" fill="{c("muted")}">pT &gt; 10 GeV, ΔR(jet, particle) &lt; 0.02, jet pT 2.5–5 TeV, |η| &lt; 1.2; 1,000 events, {g["ncore"]:,} particles</text>']
    for j, (key, slot, name) in enumerate(CLASSES):
        x, yy = ML + (j % 3) * 185, 32 + (j // 3) * 20
        o.append(f'<rect x="{x}" y="{yy}" width="11" height="11" rx="2" fill="{c(slot)}"/><text x="{x + 15}" y="{yy + 10}" fill="{c("ink")}" font-size="12">{esc(name)}</text>')
    for v in range(int(X0), int(X1) + 1, 5):
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{MT}" y2="{yb}" stroke="{c("grid")}"/>')
        o.append(f'<text x="{px(v):.1f}" y="{yb + 16}" text-anchor="middle" fill="{c("muted")}">{v}</text>')
    o.append(f'<text x="{ML}" y="{yb + 34}" fill="{c("ink")}">track efficiency in the core [%]</text>')
    # start row: ACTS
    cum = g["acts"]
    y = MT + (ROW - BAR) / 2
    o.append(f'<text x="{ML - 10}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}" font-weight="600">ACTS</text>')
    o.append(f'<line x1="{px(cum):.1f}" x2="{px(cum):.1f}" y1="{y:.1f}" y2="{y + BAR:.1f}" stroke="{c("ink")}" stroke-width="2"/>')
    o.append(f'<text x="{px(cum) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("ink")}" font-weight="600">{cum:.1f}</text>')
    for i, (key, label) in enumerate(CAUSES):
        grp = g["groups"].get(key, {"total": 0, "by_class": {}})
        y = MT + (i + 1) * ROW + (ROW - BAR) / 2
        o.append(f'<text x="{ML - 10}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}">{i + 1}. {esc(label)}</text>')
        o.append(f'<line x1="{px(cum):.1f}" x2="{px(cum):.1f}" y1="{y - (ROW - BAR):.1f}" y2="{y:.1f}" stroke="{c("muted")}" stroke-dasharray="2 2"/>')
        for ck, slot, name in CLASSES:
            v = grp["by_class"].get(ck, 0)
            if v <= 0:
                continue
            w = px(cum + v) - px(cum)
            o.append(f'<g><title>{esc(label)}, {esc(name)}: {v:.1f} points</title><rect x="{px(cum) + 1:.1f}" y="{y:.1f}" width="{max(w - 2, 1):.1f}" height="{BAR}" rx="3" fill="{c(slot)}"/></g>')
            cum += v
        o.append(f'<text x="{px(cum) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("ink")}" stroke="{c("surface")}" stroke-width="5" paint-order="stroke">+{grp["total"]:.1f} → <tspan font-weight="600">{cum:.1f}</tspan></text>')
    xl = px(g["legacy"])
    o.append(f'<line x1="{xl:.1f}" x2="{xl:.1f}" y1="{MT - 4}" y2="{yb}" stroke="{c("ink")}" stroke-width="1.5" stroke-dasharray="5 4"/>')
    o.append(f'<text x="{xl - 6:.1f}" y="{MT + ROW / 2 + 4}" text-anchor="end" fill="{c("ink")}">legacy {g["legacy"]:.1f}</text>')
    o.append(f'<text x="20" y="{yb + 54}" fill="{c("muted")}">After step 4 ACTS finds every particle legacy finds ({cum:.1f}%). Legacy is {g["acts_only"]:.1f} points lower: ACTS also finds particles legacy misses.</text>')
    o.append("</svg>")
    return "\n".join(o)


def main():
    g = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    open(f"{out}/gap.svg", "w").write(svg(g, False))
    p = f"{out}/inline.json"
    lo = json.load(open(p)) if os.path.exists(p) else {}
    lo["gap"] = svg(g, True)
    json.dump(lo, open(p, "w"))


if __name__ == "__main__":
    main()
