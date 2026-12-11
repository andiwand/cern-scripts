#!/usr/bin/env python3
"""SVG of the dense-core gap by cause (gap.json from ckfdiag.py): one stacked horizontal bar per cause, segments
by where ACTS lost the candidate; same two flavours as figures.py (fixed colours / CSS variables).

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
          ("pure seed", "Pure seed"),
          ("no matched seed", "No matched seed")]
CLASSES = [("failed selection", "s2", "failed track selection"), ("shared-hit cut", "s1", "shared-hit cut"),
           ("stored", "s3", "stored, matched elsewhere"), ("dropped by branch stopper", "s4", "dropped by branch stopper"),
           ("duplicate seed", "s7", "seed skipped as duplicate"), ("-", "s5", "no matched seed")]
W, H, ML, MR, MT, ROW, BAR = 860, 350, 270, 70, 84, 44, 24


def svg(g, inline):
    c = (lambda s: f"var(--{s})") if inline else (lambda s: HEX[s])
    xmax = 8.0
    px = lambda v: ML + v / xmax * (W - ML - MR)  # noqa: E731
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" font-family="system-ui,sans-serif" font-size="13" xmlns="http://www.w3.org/2000/svg">',
         "<title>Core particles found by legacy and lost by ACTS, by cause</title>",
         f'<text x="{ML}" y="18" fill="{c("muted")}">pT &gt; 10 GeV, ΔR(jet, particle) &lt; 0.02, jet pT 2.5–5 TeV, |η| &lt; 1.2; 1,000 events, {g["ncore"]:,} particles</text>']
    # legend, one row
    for j, (key, slot, name) in enumerate(CLASSES):
        x, yy = ML + (j % 3) * 185, 32 + (j // 3) * 20
        o.append(f'<rect x="{x}" y="{yy}" width="11" height="11" rx="2" fill="{c(slot)}"/><text x="{x + 15}" y="{yy + 10}" fill="{c("ink")}" font-size="12">{esc(name)}</text>')
    for v in range(0, int(xmax) + 1, 2):
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{MT}" y2="{MT + ROW * (len(CAUSES) + 1)}" stroke="{c("grid")}"/>')
        o.append(f'<text x="{px(v):.1f}" y="{MT + ROW * (len(CAUSES) + 1) + 16}" text-anchor="middle" fill="{c("muted")}">{v}</text>')
    o.append(f'<text x="{ML}" y="{H - 6}" fill="{c("ink")}">% of core particles</text>')
    for i, (key, label) in enumerate(CAUSES):
        grp = g["groups"].get(key, {"total": 0, "by_class": {}})
        y = MT + i * ROW + (ROW - BAR) / 2
        o.append(f'<text x="{ML - 10}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}">{esc(label)}</text>')
        x0 = 0.0
        for ck, slot, name in CLASSES:
            v = grp["by_class"].get(ck, 0)
            if v <= 0:
                continue
            w = px(x0 + v) - px(x0)
            o.append(f'<g><title>{esc(label)}, {esc(name)}: {v:.1f}%</title><rect x="{px(x0) + 1:.1f}" y="{y:.1f}" width="{max(w - 2, 1):.1f}" height="{BAR}" rx="3" fill="{c(slot)}"/></g>')
            x0 += v
        o.append(f'<text x="{px(x0) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("ink")}" font-weight="600">{grp["total"]:.1f}</text>')
    y = MT + len(CAUSES) * ROW + (ROW - BAR) / 2
    o.append(f'<text x="{ML - 10}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("muted")}">Found by ACTS only (offsets)</text>')
    o.append(f'<g><title>found by ACTS, not by legacy: {g["acts_only"]:.1f}%</title><rect x="{px(0) + 1:.1f}" y="{y:.1f}" width="{px(g["acts_only"]) - px(0) - 2:.1f}" height="{BAR}" rx="3" fill="none" stroke="{c("muted")}" stroke-width="1.5" stroke-dasharray="4 3"/></g>')
    o.append(f'<text x="{px(g["acts_only"]) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("muted")}">−{g["acts_only"]:.1f}</text>')
    tot = sum(v["total"] for v in g["groups"].values())
    o.append(f'<text x="{W - 8}" y="{H - 6}" text-anchor="end" fill="{c("ink")}">net gap {tot - g["acts_only"]:.1f} points (legacy {g["legacy"]:.1f}%, ACTS {g["acts"]:.1f}%)</text>')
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
