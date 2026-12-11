#!/usr/bin/env python3
"""Figures of the GBTS dense-core note from the files in its companion folder. Each figure is written as a standalone
SVG (fixed colours) and added to inline.json (CSS variables, light / dark) for dense-env/page.py.

  lut      allowed abs(tau) vs cluster length: default table and slope fix (gbts_ml_pixel_barrel_loose*.lut)
  reach    pure pixel seed by pixel-layer class, per GBTS variant (gbtsreach-<variant>.txt)
  scan     core track efficiency vs pixel seeds per event, all GBTS variants (zp-summary.txt)
  gapgbts  gap to legacy by cause, GBTS variants (gap-<variant>.json)
  gapckf   gap to legacy by cause, CKF changes on top of the fix (gap-<variant>.json)
  ckf      core efficiency, core duplicates, fakes of the CKF changes (zp-ckf-summary.txt, gaphits-<variant>.txt)
  hits     gap particles: clusters picked by ACTS vs legacy pixel hits, by seed class (gaphits-lutnomin_c60.txt)
  cpu      serial CPU change at mu = 200 per algorithm (cpu.txt)
  cpuambi  the same for the ambiguity resolution after the CKF with branching (cpu-ambi.txt)
  seeder   triplet seeder vs GBTS fix with the same CKF settings: efficiency, fakes, track finding (zp-seeder-summary.txt)
  gapseeder gap to legacy by cause, triplet seeder vs GBTS fix (gap-<variant>.json)
  shared   gap particles lost at the shared-hit cut: shared measurements by kind (sharedcut-lutnomin_c60.txt)

usage: gbtsfig.py <companion dir>
"""
import json, math, os, re, sys
from html import escape as esc

D = sys.argv[1]
HEX = {"s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s4": "#f2a600", "s5": "#ee7fac", "s6": "#008a17",
       "s7": "#6a4ce2", "ink": "#191919", "muted": "#666666", "grid": "#e6e6e6", "surface": "#ffffff"}
W = 860
NAME = {"base": "default", "lutnomin": "slope fix", "noml": "table off", "lutnomin_c60": "slope fix + clone 0.6 (the fix)",
        "noml_noclone": "table off + clone removal off", "loose": "all GBTS cuts loosened",
        "lutnomin_c60_nofos": "+ stay-on-seed off", "lutnomin_c60_sh": "+ shared hits ≤ 10",
        "lutnomin_c60_b2_sh": "+ branching, shared hits ≤ 10", "lutnomin_c60_mr": "+ MR 92676 (strip barrel 0–1)",
        "lutnomin_c60_mrsb": "+ MR, all strip barrel layers", "lutnomin_c60_mrst": "+ MR, all strip layers",
        "lutnomin_c60_mrall": "+ MR, all pixel and strip layers", "lutnomin_c60_mrall_allseeds": "+ MR, all layers, strip seeds too",
        "lutnomin_c60_mr_nostop": "+ MR without the early stop", "base_mr": "default + MR 92676",
        "lutnomin_c60_mr_bb": "+ best branch, MR layers", "lutnomin_c60_mrall_bb": "+ best branch, all layers",
        "lutnomin_c60_mrall_mr3_bb": "+ best branch, all layers, 3 per surface",
        "lutnomin_c60_mrall_allseeds_bb": "+ best branch, all layers and seeds", "lutnomin_c60_b2_bb": "+ best branch, branching everywhere",
        "lutnomin_c60_ambi": "+ ambiguity resolution after the CKF", "lutnomin_c60_b2_ambi": "+ branching everywhere, ambi after",
        "lutnomin_c60_mrall_ambi": "+ 2 per surface all layers, ambi after",
        "base_grid": "triplet seeder", "base_grid_ambi": "triplet seeder + ambi after",
        "base_grid_b2_ambi": "triplet seeder + branching, ambi after", "base_grid_sh": "triplet seeder + shared hits ≤ 10"}
SEEDER = {"lutnomin_c60": "GBTS fix", "lutnomin_c60_ambi": "GBTS fix + ambi after",
          "lutnomin_c60_b2_ambi": "GBTS fix + branching, ambi after", "lutnomin_c60_sh": "GBTS fix + shared hits ≤ 10"}


def col(inline):
    return (lambda s: f"var(--{s})") if inline else (lambda s: HEX[s])


def head(h, title, c):
    return [f'<svg viewBox="0 0 {W} {h}" role="img" font-family="system-ui,sans-serif" font-size="13" xmlns="http://www.w3.org/2000/svg">',
            f"<title>{esc(title)}</title>"]


def legend(o, items, x, y, c, step=None):
    """One row of legend items from x, wrapping at the right edge; returns the y of the last row."""
    xx, x0 = x, x
    for slot, name, shape in items:
        w = step or 30 + 6.6 * len(name)
        if xx + w > W - 10 and xx > x0:
            xx, y = x0, y + 20
        if shape == "dot":
            o.append(f'<circle cx="{xx + 5}" cy="{y - 4}" r="5" fill="{c(slot)}"/>')
        else:
            o.append(f'<rect x="{xx}" y="{y - 10}" width="11" height="11" rx="2" fill="{c(slot)}"/>')
        o.append(f'<text x="{xx + 16}" y="{y}" fill="{c("ink")}" font-size="12">{esc(name)}</text>')
        xx += w
    return y


def xaxis(o, px, ticks, y0, y1, c, label, fmt=str, lx=None):
    for v in ticks:
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{y0}" y2="{y1}" stroke="{c("grid")}"/>')
        o.append(f'<text x="{px(v):.1f}" y="{y1 + 16}" text-anchor="middle" fill="{c("muted")}">{fmt(v)}</text>')
    o.append(f'<text x="{lx if lx is not None else px(ticks[0])}" y="{y1 + 34}" fill="{c("ink")}">{esc(label)}</text>')


def dotplot(rows, series, vals, x0, x1, ticks, xlabel, title, inline, ML=250, err=None, fmt=str, note=None, ref=None):
    """rows: labels; series: (slot, name); vals[r][s]: value or None; err[r][s]: half-width."""
    c = col(inline)
    ROW, MR = 34, 30
    o = []
    MT = legend(o, [(s, n, "dot") for s, n in series], 20, 22, c) + 30 + (10 if ref else 0)
    yb = MT + ROW * len(rows)
    H = yb + 46 + (20 if note else 0)
    px = lambda v: ML + (v - x0) / (x1 - x0) * (W - ML - MR)  # noqa: E731
    o = head(H, title, c) + o
    xaxis(o, px, ticks, MT - 6, yb, c, xlabel, fmt)
    if ref:
        v, lab = ref
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{MT - 10}" y2="{yb}" stroke="{c("ink")}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        o.append(f'<text x="{px(v) + 5:.1f}" y="{MT - 14}" fill="{c("ink")}" font-size="12">{esc(lab)}</text>')
    for i, r in enumerate(rows):
        y = MT + ROW * i + ROW / 2
        o.append(f'<text x="{ML - 12}" y="{y + 4:.1f}" text-anchor="end" fill="{c("ink")}">{esc(r)}</text>')
        vs = [v for v in vals[i] if v is not None]
        if len(vs) > 1:
            o.append(f'<line x1="{px(min(vs)):.1f}" x2="{px(max(vs)):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{c("grid")}" stroke-width="2"/>')
        for j, (slot, name) in enumerate(series):
            v = vals[i][j]
            if v is None:
                continue
            e = err[i][j] if err else 0
            yy = y + (j - (len(series) - 1) / 2) * (4 if err else 0)
            tip = f"{r}, {name}: {fmt(v)}" + (f" ± {fmt(e)}" if e else "")
            g = f'<g><title>{esc(tip)}</title>'
            if e:
                g += f'<line x1="{px(v - e):.1f}" x2="{px(v + e):.1f}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="{c(slot)}" stroke-width="2"/>'
            g += f'<circle cx="{px(v):.1f}" cy="{yy:.1f}" r="5.5" fill="{c(slot)}" stroke="{c("surface")}" stroke-width="2"/></g>'
            o.append(g)
    if note:
        o.append(f'<text x="20" y="{H - 8}" fill="{c("muted")}" font-size="12">{esc(note)}</text>')
    o.append("</svg>")
    return "\n".join(o)


# --- data
def summary(p):
    out = {}
    for ln in open(p):
        f = ln.split()
        if f and f[0] != "variant" and len(f) >= 8:
            out[f[0]] = {"pure": float(f[1]), "core": float(f[3]), "all": float(f[4]), "fakes": float(f[5]), "ppp": float(f[6]),
                         "sss": float(f[7]), "tf": float(f[12]) if len(f) > 12 else None}
    return out


def reach(v):
    t = open(f"{D}/gbtsreach-{v}.txt").read()
    g = lambda pat: float(re.search(pat + r"\s+\d+\s+([0-9.]+)", t).group(1))  # noqa: E731
    return [g(r"\n< 4 layers"), g(r">= 4 layers, < 4 alone"), g(r">= 4 layers alone"), g(r"\nall")]


def gaphits(v):
    t = open(f"{D}/gaphits-{v}.txt").read()
    rows = {}
    for m in re.finditer(r"\n(PPP|SSS) (pure seed|foreign in seed)\s+(\d+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)", t):
        rows[(m.group(1), m.group(2))] = [float(m.group(k)) for k in range(3, 9)]
    dup = re.search(r"duplicates\)\s+([0-9.]+)%", t)
    return rows, float(dup.group(1)) if dup else None


# --- figures
def fig_lut(inline):
    c = col(inline)
    def rd(p):
        return [[float(x) for x in ln.split()] for ln in open(p) if ln.strip()]
    a = [r for r in rd(f"{D}/gbts_ml_pixel_barrel_loose.lut") if r[1] > -50]  # -100: no cut
    ML, MR, MT, H = 70, 30, 56, 380
    yb = H - 60
    x1 = max(r[0] for r in a) + 0.075
    y1 = 8.0
    px = lambda v: ML + v / x1 * (W - ML - MR)  # noqa: E731
    py = lambda v: yb - min(v, y1) / y1 * (yb - MT)  # noqa: E731
    o = head(H, "Barrel pixel cluster-length table: allowed track slope vs cluster length in z", c)
    legend(o, [("s1", "allowed by the default table", "box"), ("s2", "added by the slope fix (lower bound 0)", "box")], ML, 22, c, step=260)
    for v in range(0, 9, 2):
        o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{c("grid")}"/><text x="{ML - 8}" y="{py(v) + 4:.1f}" text-anchor="end" fill="{c("muted")}">{v}</text>')
    o.append(f'<text x="14" y="{MT - 10}" fill="{c("ink")}">abs(τ) = abs(dz/dr) = sinh abs(η)</text>')
    for r in a:
        w, lo, hi = r[0], r[1], r[2]
        xa, xb = px(w - 0.025), px(w + 0.025)
        tip = f"cluster length {w:.2f} mm: allowed abs(τ) {lo:.2f}–{hi:.2f}"
        if lo > 0:
            o.append(f'<g><title>{esc(tip)}; slope fix: 0–{hi:.2f}</title><rect x="{xa + 1:.1f}" y="{py(lo):.1f}" width="{xb - xa - 2:.1f}" height="{py(0) - py(lo):.1f}" fill="{c("s2")}" opacity="0.85"/></g>')
        o.append(f'<g><title>{esc(tip)}</title><rect x="{xa + 1:.1f}" y="{py(hi):.1f}" width="{xb - xa - 2:.1f}" height="{py(lo) - py(hi):.1f}" fill="{c("s1")}"/></g>')
    for eta, lab in ((1.2, "abs(η) = 1.2: edge of the jet-core selection"), (0.6, "abs(η) = 0.6")):
        y = py(math.sinh(eta))
        o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{y:.1f}" y2="{y:.1f}" stroke="{c("ink")}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        o.append(f'<text x="{W - MR - 4}" y="{y - 5:.1f}" text-anchor="end" fill="{c("ink")}" font-size="12" stroke="{c("surface")}" stroke-width="4" paint-order="stroke">{esc(lab)}</text>')
    for v in [x / 10 for x in range(0, 17, 2)]:
        if v <= x1:
            o.append(f'<text x="{px(v):.1f}" y="{yb + 16}" text-anchor="middle" fill="{c("muted")}">{v:.1f}</text>')
    o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{yb}" y2="{yb}" stroke="{c("muted")}"/>')
    o.append(f'<text x="{ML}" y="{yb + 36}" fill="{c("ink")}">cluster length in z [mm]; upper bounds above 8 clipped; no cut above {a[-1][0]:.2f} mm</text>')
    o.append("</svg>")
    return "\n".join(o)


def fig_reach(inline):
    vs = [("base", "s7"), ("lutnomin", "s1"), ("lutnomin_c60", "s2"), ("loose", "s3")]
    R = [reach(v) for v, _ in vs]
    rows = ["< 4 own pixel layers", "≥ 4, merged on some", "≥ 4 clean", "all core particles"]
    vals = [[R[j][i] for j in range(len(vs))] for i in range(4)]
    return dotplot(rows, [(s, NAME[v]) for v, s in vs], vals, 0, 100, list(range(0, 101, 20)),
                   "core particles with a pure pixel seed [%]", "Pure pixel seed by the particle's own pixel layers", inline, ML=200,
                   fmt=lambda v: f"{v:.0f}" if v == int(v) else f"{v:.1f}")


def fig_scan(inline):
    c = col(inline)
    S = summary(f"{D}/zp-summary.txt")
    lab = {"base": ("default", 8, 16), "lutnomin": ("slope fix (= table off)", 8, 20),
           "c50": ("clone 0.5", 8, 4), "clone75": ("clone 0.75", 8, 4), "noclone": ("clone removal off", 8, 4),
           "noclone_ps": ("+ strip clone removal off", -8, 18, "end"), "noml_c50": (None,), "lutnomin_c60_trip": (None,),
           "lutnomin_c60": ("slope fix, clone 0.6", -8, -6, "end"), "noml_c75": ("table off, clone 0.75", 8, 4),
           "noml_noclone": ("table off, clone removal off", 8, 16), "loose": ("all loosened", -8, -10, "end"),
           "tau": ("τ ratio × 2", 8, 4)}
    ML, MR, MT, H = 70, 40, 46, 440
    yb = H - 60
    x0, x1, y0, y1 = math.log10(80), math.log10(800), 65, 76
    px = lambda v: ML + (math.log10(v) - x0) / (x1 - x0) * (W - ML - MR)  # noqa: E731
    py = lambda v: yb - (v - y0) / (y1 - y0) * (yb - MT)  # noqa: E731
    o = head(H, "Core track efficiency vs pixel seeds per event, GBTS configurations", c)
    for v in (100, 200, 500):
        o.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{MT}" y2="{yb}" stroke="{c("grid")}"/><text x="{px(v):.1f}" y="{yb + 16}" text-anchor="middle" fill="{c("muted")}">{v}</text>')
    for v in range(66, 77, 2):
        o.append(f'<line x1="{ML}" x2="{W - MR}" y1="{py(v):.1f}" y2="{py(v):.1f}" stroke="{c("grid")}"/><text x="{ML - 8}" y="{py(v) + 4:.1f}" text-anchor="end" fill="{c("muted")}">{v}</text>')
    o.append(f'<text x="{ML}" y="{yb + 36}" fill="{c("ink")}">pixel seeds per event (log scale; strip seeds 108, with strip clone removal off 2,568)</text>')
    o.append(f'<text x="14" y="{MT - 14}" fill="{c("ink")}">core track efficiency [%]</text>')
    for v, d in S.items():
        if v not in lab:
            continue
        l = lab[v]
        x, y = px(d["ppp"]), py(d["core"])
        slot = "s2" if v in ("lutnomin", "lutnomin_c60") else "s7" if v == "base" else "s1"
        o.append(f'<g><title>{esc(l[0] or NAME.get(v, v))}: {d["core"]:.1f}%, {d["ppp"]:.0f} pixel seeds per event</title><circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{c(slot)}" stroke="{c("surface")}" stroke-width="2"/></g>')
        if l[0] is None:
            continue
        anchor = l[3] if len(l) > 3 else "start"
        o.append(f'<text x="{x + l[1]:.1f}" y="{y + l[2] - 4:.1f}" text-anchor="{anchor}" fill="{c("ink")}" font-size="12">{esc(l[0])}</text>')
    o.append("</svg>")
    return "\n".join(o)


CAUSE = [("strip seed with a foreign space point", "s2", "strip seed with a foreign space point"),
         ("pixel seed with a foreign cluster", "s1", "pixel seed with a foreign cluster"),
         ("no matched seed", "s5", "no matched seed"), ("pure seed", "s4", "pure seed, lost in the CKF")]


def fig_gap(vs, title, inline, ML=290, names=None):
    names = names or NAME
    c = col(inline)
    G = [json.load(open(f"{D}/gap-{v}.json")) for v in vs]
    MT, ROW, BAR, MR = 74, 38, 20, 30
    yb = MT + ROW * len(vs)
    H = yb + 66
    tot = [sum(g["groups"].get(k, {"total": 0})["total"] for k, _, _ in CAUSE) for g in G]
    x0, x1 = -8, max(27, max(tot) + 9)
    px = lambda v: ML + (v - x0) / (x1 - x0) * (W - ML - MR)  # noqa: E731
    o = head(H, title, c)
    items = [(s, n, "box") for _, s, n in CAUSE] + [("grid", "found by ACTS only (subtracted)", "box")]
    for j, it in enumerate(items):
        legend(o, [it], 20 + (j % 3) * 280, 20 + (j // 3) * 20, c)
    o.append(f'<circle cx="{20 + 2 * 280 + 5}" cy="{36}" r="5" fill="{c("ink")}"/><text x="{20 + 2 * 280 + 16}" y="40" fill="{c("ink")}" font-size="12">net gap = legacy − ACTS</text>')
    xaxis(o, px, list(range(-5, 21, 5)), MT - 6, yb, c, "points of core track efficiency (legacy 84.1%)")
    o.append(f'<line x1="{px(0):.1f}" x2="{px(0):.1f}" y1="{MT - 6}" y2="{yb}" stroke="{c("muted")}"/>')
    for i, (v, g) in enumerate(zip(vs, G)):
        y = MT + ROW * i + (ROW - BAR) / 2
        o.append(f'<text x="{ML - 12}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}">{esc(names.get(v, v))}</text>')
        a = g["acts_only"]
        o.append(f'<g><title>{esc(names.get(v, v))}: found by ACTS only {a:.1f}</title><rect x="{px(-a):.1f}" y="{y:.1f}" width="{px(0) - px(-a) - 1:.1f}" height="{BAR}" rx="3" fill="{c("grid")}"/></g>')
        cum = 0
        for key, slot, name in CAUSE:
            t = g["groups"].get(key, {"total": 0})["total"]
            if t > 0:
                o.append(f'<g><title>{esc(names.get(v, v))}, {esc(name)}: {t:.1f} points</title><rect x="{px(cum) + 1:.1f}" y="{y:.1f}" width="{max(px(cum + t) - px(cum) - 2, 1):.1f}" height="{BAR}" rx="3" fill="{c(slot)}"/></g>')
            cum += t
        net = g["legacy"] - g["acts"]
        o.append(f'<g><title>net gap {net:.1f} points (ACTS {g["acts"]:.1f}%)</title><circle cx="{px(net):.1f}" cy="{y + BAR / 2:.1f}" r="5" fill="{c("ink")}" stroke="{c("surface")}" stroke-width="2"/></g>')
        o.append(f'<text x="{px(cum) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("ink")}" font-size="12">{net:.1f} · ACTS {g["acts"]:.1f}%</text>')
    o.append("</svg>")
    return "\n".join(o)


def fig_ckf(vs, inline, S=None, panels=None, title="CKF changes on top of the GBTS fix: efficiency, duplicates, fakes",
            note="dashed: legacy (84.1% / 0.7% / 0.28%)", names=None, ML=270):
    c = col(inline)
    S = S or summary(f"{D}/zp-ckf-summary.txt")
    names = names or NAME
    if panels is None:
        dup = {v: gaphits(v)[1] for v in vs}
        panels = [("core track efficiency [%]", lambda v: S[v]["core"], 60, 90, [60, 70, 80, 90], "s1", 84.1),
                  ("duplicates in the core [%]", lambda v: dup[v], 0, 60, [0, 20, 40, 60], "s2", 0.7),
                  ("fakes, all tracks [%]", lambda v: S[v]["fakes"], 0, 3.5, [0, 1, 2, 3], "s7", 0.28)]
    MT, ROW, BAR, GAP = 52, 30, 16, 22
    yb = MT + ROW * len(vs)
    H = yb + 44
    pw = (W - ML - 10 - GAP * 2) / 3
    o = head(H, title, c)
    o.append(f'<text x="{ML}" y="16" fill="{c("muted")}" font-size="12">{esc(note)}</text>')
    for i, v in enumerate(vs):
        y = MT + ROW * i + (ROW - BAR) / 2
        o.append(f'<text x="{ML - 12}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}">{esc(names.get(v, v))}</text>')
    for k, (lab, f, x0, x1, ticks, slot, ref) in enumerate(panels):
        L = ML + k * (pw + GAP)
        px = lambda x, L=L, x0=x0, x1=x1: L + (x - x0) / (x1 - x0) * pw  # noqa: E731
        o.append(f'<text x="{L}" y="{MT - 12}" fill="{c("ink")}" font-size="12.5" font-weight="600">{esc(lab)}</text>')
        for t in ticks:
            o.append(f'<line x1="{px(t):.1f}" x2="{px(t):.1f}" y1="{MT - 4}" y2="{yb}" stroke="{c("grid")}"/><text x="{px(t):.1f}" y="{yb + 16}" text-anchor="middle" fill="{c("muted")}" font-size="12">{t}</text>')
        for i, v in enumerate(vs):
            val = f(v)
            if val is None:
                continue
            y = MT + ROW * i + (ROW - BAR) / 2
            w = max(px(min(val, x1)) - px(x0), 1)
            o.append(f'<g><title>{esc(names.get(v, v))}, {esc(lab)}: {val:.2f}</title><rect x="{px(x0):.1f}" y="{y:.1f}" width="{w:.1f}" height="{BAR}" rx="3" fill="{c(slot)}"/></g>')
            txt = f"{val:.0f}" if val >= 100 else f"{val:.1f}" if k == 0 or (k == 1 and val >= 1) or val >= 10 else f"{val:.2f}"
            inside = w > pw * 0.75
            o.append(f'<text x="{px(x0) + w + (-5 if inside else 5):.1f}" y="{y + BAR / 2 + 4:.1f}" text-anchor="{"end" if inside else "start"}" fill="{c("surface") if inside else c("ink")}" font-size="12">{txt}</text>')
        if ref is not None:
            o.append(f'<line x1="{px(ref):.1f}" x2="{px(ref):.1f}" y1="{MT - 4}" y2="{yb}" stroke="{c("ink")}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    o.append("</svg>")
    return "\n".join(o)


def fig_hits(inline):
    rows, _ = gaphits("lutnomin_c60")
    keys = [(("PPP", "pure seed"), "pixel seed, pure"), (("PPP", "foreign in seed"), "pixel seed, foreign cluster"),
            (("SSS", "pure seed"), "strip seed, pure"), (("SSS", "foreign in seed"), "strip seed, foreign space point")]
    series = [("s1", "ACTS: own pixel clusters"), ("s2", "ACTS: foreign pixel clusters"), ("s4", "ACTS: foreign strip clusters"),
              ("s7", "legacy: pixel hits")]
    vals = [[rows[k][1], rows[k][2], rows[k][4], rows[k][5]] for k, _ in keys]
    labs = [f"{n} ({int(rows[k][0])})" for k, n in keys]
    return dotplot(labs, series, vals, 0, 6, list(range(0, 7)), "clusters per particle (best matched seed's candidate; legacy: best linked track)",
                   "Gap particles after the GBTS fix: what the ACTS candidate picked vs legacy's pixel hits", inline, ML=270,
                   fmt=lambda v: f"{v:.2f}" if v != int(v) else f"{v:.0f}")


def fig_cpu(inline, fn="cpu.txt", x0=-2, x1=11, ticks=range(-2, 11, 2), ref="0 = default", ref0="the default",
            title="CPU at μ = 200: change per algorithm, serial jobs"):
    t = open(f"{D}/{fn}").read().split("\n")
    vs = t[1].split()[1:]
    names = {"ActsPixelSeedingAlg": "pixel seeding", "ActsStripSeedingAlg": "strip seeding", "ActsTrackFindingAlg": "track finding",
             "ActsLargeRadiusTrackFindingAlg": "large-radius track finding", "TOTAL": "total (tracking-only job)"}
    rows, vals, errs = [], [], []
    for ln in t[2:]:
        f = ln.split()
        if not f or f[0] not in names:
            continue
        rows.append(names[f[0]])
        nums = re.findall(r"([+-][0-9.]+)% ±([0-9.]+)", ln)[1:]
        vals.append([float(a) for a, _ in nums])
        errs.append([float(b) for _, b in nums])
    series = [("s1", NAME[vs[1]].lstrip("+ ")), ("s3", NAME[vs[2]].lstrip("+ ")), ("s2", NAME[vs[3]].lstrip("+ "))]
    return dotplot(rows, series, vals, x0, x1, list(ticks), f"CPU change against {ref0} [%], mean ± error of the mean, 5 cycles",
                   title, inline, ML=210, err=errs, fmt=lambda v: f"{v:+.1f}" if v else "0", ref=(0, ref))


FIGS = {"lut": fig_lut, "reach": fig_reach, "scan": fig_scan,
        "gapgbts": lambda i: fig_gap(["base", "lutnomin", "lutnomin_c60", "noml_noclone", "loose"],
                                     "Gap to legacy by cause, GBTS configurations", i),
        "cpu": fig_cpu, "hits": fig_hits}


def fig_shared(inline):
    c = col(inline)
    t = open(f"{D}/sharedcut-lutnomin_c60.txt").read()
    blocks = re.findall(r"\n(\w+ seed, \w+): (\d+) particles, ([0-9.]+) shared measurements per track; pass if merged clusters are not counted: (\d+)%\n((?:  .*\n?)*)", t)
    segs = [("s1", "pixel, merged, own", lambda k: k == "pixel, merged, own"),
            ("s3", "strip, merged, own", lambda k: k == "strip, merged, own"),
            ("s4", "own, one particle (another track took it)", lambda k: k.endswith("one particle, own")),
            ("s2", "foreign", lambda k: k.endswith("foreign"))]
    lab = {"pixel seed, pure": "pixel seed, pure", "pixel seed, foreign": "pixel seed, foreign cluster",
           "strip seed, pure": "strip seed, pure", "strip seed, foreign": "strip seed, foreign space point"}
    ML, MT, ROW, BAR, MR = 250, 70, 38, 20, 30
    yb = MT + ROW * len(blocks)
    H = yb + 46
    x1 = 7.0
    px = lambda v: ML + v / x1 * (W - ML - MR - 150)  # noqa: E731
    o = head(H, "Gap particles lost at the shared-hit cut: what their shared measurements are", c)
    legend(o, [(sl, n, "box") for sl, n, _ in segs], 20, 22, c)
    xaxis(o, px, list(range(0, 8)), MT - 6, yb, c, "shared measurements per rejected track (on a stored track of the event)")
    for i, (klass, n, per, ok, rows) in enumerate(blocks):
        y = MT + ROW * i + (ROW - BAR) / 2
        o.append(f'<text x="{ML - 12}" y="{y + BAR / 2 + 4:.1f}" text-anchor="end" fill="{c("ink")}">{esc(lab[klass])} ({n})</text>')
        fr = {m.group(1).strip(): float(m.group(2)) for m in re.finditer(r"  (.+?)\s+([0-9.]+)%", rows)}
        cum = 0.0
        for sl, name, f in segs:
            v = float(per) * sum(x for k, x in fr.items() if f(k)) / 100
            if v > 0:
                o.append(f'<g><title>{esc(lab[klass])}, {esc(name)}: {v:.1f} per track</title><rect x="{px(cum) + 1:.1f}" y="{y:.1f}" width="{max(px(cum + v) - px(cum) - 2, 1):.1f}" height="{BAR}" rx="3" fill="{c(sl)}"/></g>')
            cum += v
        o.append(f'<text x="{px(cum) + 8:.1f}" y="{y + BAR / 2 + 4:.1f}" fill="{c("ink")}" font-size="12">{ok}% pass without merged</text>')
    o.append("</svg>")
    return "\n".join(o)


FIGS["shared"] = fig_shared
CKF_ROWS = ["lutnomin_c60", "lutnomin_c60_nofos", "lutnomin_c60_sh", "lutnomin_c60_b2_sh", "lutnomin_c60_mr",
            "lutnomin_c60_mr_nostop", "lutnomin_c60_mrall", "lutnomin_c60_mr_bb", "lutnomin_c60_mrall_bb",
            "lutnomin_c60_mrall_mr3_bb", "lutnomin_c60_b2_bb", "lutnomin_c60_ambi", "lutnomin_c60_mrall_ambi",
            "lutnomin_c60_b2_ambi"]


SEED_ROWS = ["lutnomin_c60", "base_grid", "lutnomin_c60_ambi", "base_grid_ambi", "lutnomin_c60_b2_ambi", "base_grid_b2_ambi",
             "lutnomin_c60_sh", "base_grid_sh"]


def fig_seeder(inline):
    S = summary(f"{D}/zp-seeder-summary.txt")
    panels = [("core track efficiency [%]", lambda v: S[v]["core"], 60, 90, [60, 70, 80, 90], "s1", 84.1),
              ("fakes, all tracks [%]", lambda v: S[v]["fakes"], 0, 13, [0, 4, 8, 12], "s7", 0.28),
              ("track finding [ms / event, MT]", lambda v: S[v]["tf"], 0, 650, [0, 200, 400, 600], "s4", None)]
    return fig_ckf(SEED_ROWS, inline, S=S, panels=panels, names={**NAME, **SEEDER}, ML=250,
                   title="Triplet seeder vs GBTS fix with the same CKF settings",
                   note="dashed: legacy (84.1% / 0.28%); time: no pile-up, MT, indicative")


def main():
    extra = {}
    if os.path.exists(f"{D}/cpu-ambi.txt"):
        extra["cpuambi"] = lambda i: fig_cpu(i, "cpu-ambi.txt", -10, 135, range(0, 140, 20), "0 = the fix", "the GBTS fix",
                                             "CPU at μ = 200: ambiguity resolution after the CKF, with branching")
    if os.path.exists(f"{D}/zp-seeder-summary.txt"):
        extra["seeder"] = fig_seeder
        extra["gapseeder"] = lambda i: fig_gap(SEED_ROWS, "Gap to legacy by cause, triplet seeder vs GBTS fix", i, names={**NAME, **SEEDER})
    ck = [v for v in CKF_ROWS if os.path.exists(f"{D}/gap-{v}.json")]
    if os.path.exists(f"{D}/zp-ckf-summary.txt"):
        extra["gapckf"] = lambda i: fig_gap(ck, "Gap to legacy by cause, CKF changes on top of the GBTS fix", i)
        extra["ckf"] = lambda i: fig_ckf([v for v in ck if os.path.exists(f"{D}/gaphits-{v}.txt")], i)
    p = f"{D}/inline.json"
    lo = json.load(open(p)) if os.path.exists(p) else {}
    for k, f in {**FIGS, **extra}.items():
        open(f"{D}/{k}.svg", "w").write(f(False))
        lo[k] = f(True)
    json.dump(lo, open(p, "w"))
    print("figures:", ", ".join({**FIGS, **extra}))


if __name__ == "__main__":
    main()
