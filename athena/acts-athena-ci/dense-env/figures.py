#!/usr/bin/env python3
"""SVG figures from jetbins.json: efficiency vs truth-jet pT, points with binomial errors.

Two flavours per figure: <name>.svg (fixed colours, for the markdown note) and an inline version that uses
CSS variables (--s1 ... --s7, --ink, --muted, --grid) so that the HTML page can switch light / dark.

usage: figures.py jetbins.json <out dir>   ->  <out dir>/<name>.svg, <out dir>/inline.json {name: svg}
"""

import json
import math
from html import escape as esc
import sys

HEX = {"s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s4": "#f2a600", "s5": "#ee7fac", "s6": "#008a17",
       "s7": "#6a4ce2", "ink": "#191919", "muted": "#666666", "grid": "#e6e6e6"}
STYLE = {  # variant -> (colour slot, marker, label); colour follows the variant in every figure
    "legacy_full": ("s1", "square", "Legacy"),
    "tcs": ("s2", "circle", "ACTS"),
    "tcs_nostrip": ("s3", "triangle", "ACTS, pixel seeds only"),
    "acts": ("s4", "diamond", "ACTS, no cluster splitting"),
    "tcs_sh": ("s5", "circle", "ACTS + shared hits ≤ 10"),
    "tcs_b2_sh": ("s6", "circle", "ACTS + branching + shared hits"),
    "tcs_b2": ("s7", "circle", "ACTS + branching"),
}
W, H, ML, MR, MT, MB = 860, 340, 58, 225, 34, 46


def col(slot, inline):
    return f"var(--{slot})" if inline else HEX[slot]


def marker(kind, x, y, c, filled, inline):
    s = 4.5
    fill = c if filled else col("surface", inline) if inline else "#ffffff"
    a = f'fill="{fill}" stroke="{c}" stroke-width="1.6"'
    if kind == "square":
        return f'<rect x="{x - s:.1f}" y="{y - s:.1f}" width="{2 * s}" height="{2 * s}" {a}/>'
    if kind == "triangle":
        return f'<path d="M{x:.1f},{y - s - 1:.1f}L{x + s + 0.5:.1f},{y + s:.1f}L{x - s - 0.5:.1f},{y + s:.1f}Z" {a}/>'
    if kind == "diamond":
        return f'<path d="M{x:.1f},{y - s - 1:.1f}L{x + s + 1:.1f},{y:.1f}L{x:.1f},{y + s + 1:.1f}L{x - s - 1:.1f},{y:.1f}Z" {a}/>'
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s}" {a}/>'


def figure(jb, sel, lines, ylo, yhi, ylabel, note, inline):
    """lines: list of (variant, key, dashed, filled, label or None)."""
    edges, n = jb["edges"], jb["selections"][sel]["n"]
    x0, x1 = edges[0], edges[-1]
    px = lambda v: ML + (v - x0) / (x1 - x0) * (W - ML - MR)  # noqa: E731
    py = lambda v: MT + (yhi - v) / (yhi - ylo) * (H - MT - MB)  # noqa: E731
    ink, muted, grid = col("ink", inline), col("muted", inline), col("grid", inline)
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" font-family="system-ui,sans-serif" font-size="13" xmlns="http://www.w3.org/2000/svg">',
         f"<title>{esc(ylabel)} vs truth-jet pT, {esc(note)}</title>"]
    step = 5 if yhi - ylo > 30 else 2
    v = math.ceil(ylo / step) * step
    while v <= yhi + 1e-9:
        o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{grid}" stroke-width="1"/>')
        o.append(f'<text x="{ML - 8}" y="{py(v) + 4:.1f}" text-anchor="end" fill="{muted}">{v:g}</text>')
        v += step
    for t in range(0, 5001, 1000):
        o.append(f'<text x="{px(t):.1f}" y="{H - MB + 18}" text-anchor="middle" fill="{muted}">{t}</text>')
    o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{H - MB}" y2="{H - MB}" stroke="{muted}" stroke-width="1"/>')
    o.append(f'<text x="{(ML + W - MR) / 2:.0f}" y="{H - 8}" text-anchor="middle" fill="{ink}">truth-jet pT [GeV]</text>')
    o.append(f'<text transform="translate(14,{(MT + H - MB) / 2:.0f}) rotate(-90)" text-anchor="middle" fill="{ink}">{ylabel} [%]</text>')
    o.append(f'<text x="{ML}" y="18" fill="{muted}">{esc(note)}</text>')
    ends = []
    for var, key, dashed, filled, label in lines:
        slot, mk, name = STYLE[var]
        c = col(slot, inline)
        ys = jb["selections"][sel]["variants"][var][key]
        pts = [(px((edges[b] + edges[b + 1]) / 2), 100 * e, n[b]) for b, e in enumerate(ys) if e is not None and n[b] >= 20]
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{py(min(max(y, ylo), yhi)):.1f}" for i, (x, y, _) in enumerate(pts))
        o.append(f'<path d="{path}" fill="none" stroke="{c}" stroke-width="2"{" stroke-dasharray=\"6 4\"" if dashed else ""}/>')
        for x, y, nn in pts:
            err = 100 * math.sqrt(max(y / 100 * (1 - y / 100), 1e-9) / nn)
            yc = py(min(max(y, ylo), yhi))
            o.append(f'<g><title>{esc(label or name)}: {y:.1f} ± {err:.1f}% ({nn} particles)</title>'
                     f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{py(min(y + err, yhi)):.1f}" y2="{py(max(y - err, ylo)):.1f}" stroke="{c}" stroke-width="1.2"/>'
                     f'{marker(mk, x, yc, c, filled, inline)}'
                     f'<rect x="{x - 9:.1f}" y="{yc - 9:.1f}" width="18" height="18" fill="transparent"/></g>')
        if pts:
            ends.append([py(min(max(pts[-1][1], ylo), yhi)), label or name])
    ends.sort()
    for i in range(1, len(ends)):  # keep end labels 15 px apart
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
    for y, label in ends:
        o.append(f'<text x="{W - MR + 10}" y="{y + 4:.1f}" fill="{ink}">{esc(label)}</text>')
    o.append("</svg>")
    return "\n".join(o)


FIGS = {
    "core": ("core", [("legacy_full", "track", False, True, None), ("tcs", "track", False, True, None),
                      ("tcs_nostrip", "track", False, True, None)], "track efficiency",
             "pT > 10 GeV, r_prod < 300 mm, ΔR(jet, particle) < 0.02, jet |η| < 1.2"),
    "jet": ("jet", [("legacy_full", "track", False, True, None), ("tcs", "track", False, True, None),
                    ("tcs_nostrip", "track", False, True, None)], "track efficiency",
            "pT > 10 GeV, r_prod < 300 mm, ΔR(jet, particle) < 0.4, jet |η| < 1.2"),
    "splitting": ("core", [("acts", "track", False, True, None), ("tcs", "track", False, True, "ACTS, truth cluster splitting"),
                           ("legacy_full", "track", False, True, None)], "track efficiency",
                  "pT > 10 GeV, r_prod < 300 mm, ΔR(jet, particle) < 0.02, jet |η| < 1.2"),
    "seeds": ("core", [("tcs", "seed_any", True, False, "ACTS seed, pixel or strip"), ("tcs_nostrip", "seed_pix", True, False, "ACTS pixel seed"),
                       ("tcs", "track", False, True, "ACTS track"), ("legacy_full", "track", False, True, "Legacy track")], "efficiency",
              "pT > 10 GeV, r_prod < 300 mm, ΔR(jet, particle) < 0.02, jet |η| < 1.2"),
    "ckf": ("core", [("legacy_full", "track", False, True, None), ("tcs", "track", False, True, None), ("tcs_b2", "track", False, True, None),
                     ("tcs_sh", "track", False, True, None), ("tcs_b2_sh", "track", False, True, None)], "track efficiency",
            "pT > 10 GeV, r_prod < 300 mm, ΔR(jet, particle) < 0.02, jet |η| < 1.2"),
}


def main():
    jb = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    lo = {}
    for name, (sel, lines, ylabel, note) in FIGS.items():
        vals = [100 * e for var, key, *_ in lines for e, nn in zip(jb["selections"][sel]["variants"][var][key], jb["selections"][sel]["n"])
                if e is not None and nn >= 20]
        ylo, yhi = 5 * math.floor((min(vals) - 3) / 5), min(100, 5 * math.ceil((max(vals) + 2) / 5))
        open(f"{out}/{name}.svg", "w").write(figure(jb, sel, lines, ylo, yhi, ylabel, note, False))
        lo[name] = figure(jb, sel, lines, ylo, yhi, ylabel, note, True)
    json.dump(lo, open(f"{out}/inline.json", "w"))


if __name__ == "__main__":
    main()
