// Interactive detector map of the pixsplit validation note. Injected into the note HTML by
// report.py together with report_data.json (<script id="report-data">). Everything is
// computed in the browser from per-ring histograms: core widths (1.4826 x MAD, interpolated
// in the bins), pull rms, number-network AUC and split fractions.
(async () => {
  const D = JSON.parse(document.getElementById("report-data").textContent);
  const SVGNS = "http://www.w3.org/2000/svg";
  const COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"];
  const NUMCOL = { deployed: "#008a17", pixsplit: "#ee7fac" };

  async function decode(b64, T) {
    const bin = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const s = new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new T(await new Response(s).arrayBuffer());
  }
  const RES = await decode(D.res, Uint16Array), PULL = await decode(D.pull, Uint16Array);
  const P2 = await decode(D.pull2, Float32Array), NUM = await decode(D.number, Uint16Array);
  const R = D.rings.length, M = D.methods.length, E = D.errors.length, K = D.kinds.length;
  const NM = D.number_models.length, NB = D.number_bins;
  const nres = D.res_bins[2] + 2, npull = D.pull_bins[2] + 2;

  // ---- aggregation and metrics ----
  function aggregate(sel) {
    const res = new Float64Array(M * 2 * nres), pull = new Float64Array(M * 2 * npull);
    const p2 = new Float64Array(M * E * 4), num = new Float64Array(NM * K * NB);
    for (const r of sel) {
      for (let i = 0; i < res.length; i++) res[i] += RES[r * res.length + i];
      for (let i = 0; i < pull.length; i++) pull[i] += PULL[r * pull.length + i];
      for (let i = 0; i < p2.length; i++) p2[i] += P2[r * p2.length + i];
      for (let i = 0; i < num.length; i++) num[i] += NUM[r * num.length + i];
    }
    return { res, pull, p2, num };
  }
  const slice = (a, n, i) => a.subarray(i * n, (i + 1) * n);
  const sum = (a) => a.reduce((s, v) => s + v, 0);

  function core(h, [lo, hi, n]) {
    const N = sum(h);
    if (N < 30) return NaN;
    const w = (hi - lo) / n, cum = [h[0]];
    for (let i = 1; i <= n; i++) cum.push(cum[i - 1] + h[i]);
    const C = (x) => {
      if (x <= lo) return h[0];
      if (x >= hi) return cum[n];
      const t = (x - lo) / w, i = Math.floor(t);
      return cum[i] + (t - i) * h[i + 1];
    };
    const solve = (f, a, b) => { for (let k = 0; k < 50; k++) { const m = (a + b) / 2; f(m) < N / 2 ? (a = m) : (b = m); } return (a + b) / 2; };
    const med = solve(C, lo, hi);
    const d = solve((d) => C(med + d) - C(med - d), 0, hi - lo);
    return med + d >= hi || med - d <= lo ? Infinity : 1.4826 * d;
  }

  function position(a) {
    return D.methods.map((name, m) => {
      const o = { name, best: D.best_error[m], n: sum(slice(a.res, nres, m * 2)) };
      for (let k = 0; k < 2; k++) {
        o["core" + k] = core(slice(a.res, nres, m * 2 + k), D.res_bins);
        o["pcore" + k] = core(slice(a.pull, npull, m * 2 + k), D.pull_bins);
        for (let e = 0; e < E; e++) {
          const i = ((m * E + e) * 2 + k) * 2;
          o[`rms${k}_${D.errors[e]}`] = a.p2[i + 1] > 30 ? Math.sqrt(a.p2[i] / a.p2[i + 1]) : NaN;
        }
      }
      return o;
    });
  }

  function number(a) {
    const single = ["clean", "delta", "other"], multi = ["2", "3+"];
    return D.number_models.map((name, j) => {
      const h = (kind) => slice(a.num, NB, j * K + D.kinds.indexOf(kind));
      const add = (kinds) => { const s = new Float64Array(NB); for (const k of kinds) h(k).forEach((v, i) => (s[i] += v)); return s; };
      const neg = add(single), pos = add(multi), nn = sum(neg), np = sum(pos);
      let below = 0, auc = 0;
      for (let i = 0; i < NB; i++) { auc += pos[i] * (below + neg[i] / 2); below += neg[i]; }
      const o = { name, single: nn, multi: np, auc: nn > 30 && np > 10 ? auc / (nn * np) : NaN };
      const cut = D.number_split[name];
      for (const k of D.kinds) { const v = h(k), n = sum(v); o[k] = n > 10 ? (100 * sum(v.subarray(cut))) / n : NaN; o["n" + k] = n; }
      return o;
    });
  }

  // ---- helpers ----
  const el = (tag, attrs = {}, parent) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (parent) parent.appendChild(e);
    return e;
  };
  const fmt = (v, d = 2) => (Number.isNaN(v) ? "–" : v === Infinity ? "&gt; range" : v.toFixed(d));
  const tip = document.getElementById("rp-tip");
  function showTip(ev, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let x = ev.clientX + 14, y = ev.clientY + 14;
    if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }
  const hideTip = () => (tip.hidden = true);
  const ringName = (g) => `${g.bec ? "endcap" : "barrel"} L${g.layer} ring ${g.etamod}`;

  // ---- per-ring metric for the map colour ----
  const perRing = [];
  for (let r = 0; r < R; r++) { const a = aggregate([r]); perRing.push({ pos: position(a), num: number(a) }); }
  const METRICS = {
    "core x [µm]": { get: (p, m) => p.pos[m].core0, src: "pos" },
    "core y [µm]": { get: (p, m) => p.pos[m].core1, src: "pos" },
    "pull rms x": { get: (p, m) => p.pos[m][`rms0_${D.best_error[m]}`], src: "pos" },
    "pull rms y": { get: (p, m) => p.pos[m][`rms1_${D.best_error[m]}`], src: "pos" },
    "number AUC": { get: (p, j) => p.num[j].auc, src: "num" },
    "2-particle split [%]": { get: (p, j) => p.num[j]["2"], src: "num" },
    "δ split [%]": { get: (p, j) => p.num[j].delta, src: "num" },
  };
  const metricSel = document.getElementById("rp-metric"), whoSel = document.getElementById("rp-who");
  for (const k of Object.keys(METRICS)) metricSel.add(new Option(k, k));
  function fillWho() {
    const src = METRICS[metricSel.value].src, prev = whoSel.value;
    whoSel.innerHTML = "";
    (src === "pos" ? D.methods : D.number_models).forEach((n, i) => whoSel.add(new Option(src === "num" ? `number ${n}` : n, i)));
    const keep = [...whoSel.options].find((o) => o.text === prev || o.value === prev);
    whoSel.value = keep ? keep.value : src === "pos" ? D.methods.indexOf("pos1 pixsplit") : D.number_models.indexOf("pixsplit");
  }

  // ---- map ----
  const map = document.getElementById("rp-map");
  const W = 960, H = 360, ml = 50, mr = 12, mt = 10, mb = 34, ZMAX = 3000, RMAX = 340;
  const sx = (z) => ml + (z / ZMAX) * (W - ml - mr), sy = (r) => H - mb - (r / RMAX) * (H - mt - mb);
  const iz = (x) => ((x - ml) / (W - ml - mr)) * ZMAX, ir = (y) => ((H - mb - y) / (H - mt - mb)) * RMAX;
  map.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const axes = el("g", { class: "rp-axis" }, map);
  for (let z = 0; z <= ZMAX; z += 500) {
    el("line", { x1: sx(z), x2: sx(z), y1: sy(0), y2: sy(0) + 4 }, axes);
    el("text", { x: sx(z), y: H - mb + 17, "text-anchor": "middle" }, axes).textContent = z;
  }
  for (let r = 0; r <= 300; r += 100) {
    el("line", { x1: ml - 4, x2: ml, y1: sy(r), y2: sy(r) }, axes);
    el("text", { x: ml - 7, y: sy(r) + 4, "text-anchor": "end" }, axes).textContent = r;
  }
  el("text", { x: W - mr, y: H - 4, "text-anchor": "end" }, axes).textContent = "|z| [mm]";
  el("text", { x: 11, y: (mt + H - mb) / 2, "text-anchor": "middle", transform: `rotate(-90 11 ${(mt + H - mb) / 2})` }, axes).textContent = "r [mm]";
  el("line", { x1: ml, x2: W - mr, y1: sy(0), y2: sy(0) }, axes);
  el("line", { x1: ml, x2: ml, y1: sy(0), y2: mt }, axes);
  const etaG = el("g", { class: "rp-eta" }, map);
  for (const eta of [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4]) {
    const t = Math.tan(2 * Math.atan(Math.exp(-eta)));
    let z = ZMAX, r = z * t;
    if (r > RMAX) { r = RMAX; z = r / t; }
    el("line", { x1: sx(0), y1: sy(0), x2: sx(z), y2: sy(r) }, etaG);
    const lab = el("text", { x: sx(z) + (r === RMAX ? 0 : -3), y: sy(r) + (r === RMAX ? -2 : -3), "text-anchor": r === RMAX ? "middle" : "end" }, etaG);
    lab.textContent = `η ${eta}`;
  }
  const ringG = el("g", {}, map);
  const rects = D.rings.map((g, i) => {
    const x0 = sx(g.z[0]), x1 = sx(g.z[1]), y0 = sy(g.r[1]), y1 = sy(g.r[0]);
    const w = Math.max(x1 - x0, 4), h = Math.max(y1 - y0, 4);
    const rc = el("rect", { x: (x0 + x1) / 2 - w / 2, y: (y0 + y1) / 2 - h / 2, width: w, height: h, rx: 1, class: "rp-ring" }, ringG);
    rc.dataset.i = i;
    return rc;
  });
  const band = el("rect", { class: "rp-band", visibility: "hidden" }, map);

  // sequential single-hue ramp, light (low) to dark (high)
  const ramp = (t) => `hsl(${212}, ${70 + 10 * t}%, ${88 - 58 * t}%)`;
  let mval = [];
  function colourMap() {
    const met = METRICS[metricSel.value], j = +whoSel.value;
    mval = perRing.map((p, i) => (D.rings[i].n < 200 && met.src === "pos" ? NaN : met.get(p, j)));
    const fin = mval.filter((v) => Number.isFinite(v)).sort((a, b) => a - b);
    const vmin = fin[Math.floor(0.02 * (fin.length - 1))], vmax = fin[Math.floor(0.98 * (fin.length - 1))];
    rects.forEach((rc, i) => {
      const v = mval[i];
      rc.style.fill = Number.isFinite(v) ? ramp(Math.min(1, Math.max(0, (v - vmin) / (vmax - vmin || 1)))) : "var(--line)";
    });
    const lg = document.getElementById("rp-legend");
    lg.innerHTML = `<span>${fmt(vmin)}</span><span class="rp-ramp"></span><span>${fmt(vmax)}</span><span class="rp-muted">${metricSel.value}, ${whoSel.selectedOptions[0].text}; 2nd–98th percentile of rings</span>`;
  }

  // selection
  let sel = new Set(D.rings.map((_, i) => i));
  function setSel(s, label) { sel = s; update(label); }
  let drag = null;
  const pt = (ev) => { const p = map.createSVGPoint(); p.x = ev.clientX; p.y = ev.clientY; return p.matrixTransform(map.getScreenCTM().inverse()); };
  map.addEventListener("pointerdown", (ev) => {
    const p = pt(ev);
    drag = { x: p.x, y: p.y, add: ev.shiftKey || ev.metaKey || ev.ctrlKey, moved: false, target: ev.target };
    try { map.setPointerCapture(ev.pointerId); } catch (e) { /* synthetic events */ }
  });
  map.addEventListener("pointermove", (ev) => {
    if (drag) {
      const p = pt(ev);
      if (Math.abs(p.x - drag.x) + Math.abs(p.y - drag.y) > 5) drag.moved = true;
      if (drag.moved) {
        hideTip();
        Object.entries({ x: Math.min(p.x, drag.x), y: Math.min(p.y, drag.y), width: Math.abs(p.x - drag.x), height: Math.abs(p.y - drag.y) }).forEach(([k, v]) => band.setAttribute(k, v));
        band.setAttribute("visibility", "visible");
        const z0 = iz(Math.min(p.x, drag.x)), z1 = iz(Math.max(p.x, drag.x)), r0 = ir(Math.max(p.y, drag.y)), r1 = ir(Math.min(p.y, drag.y));
        const th = (r, z) => Math.atan2(r, z);
        document.getElementById("rp-dragtxt").textContent =
          `|z| ${Math.max(0, z0).toFixed(0)}–${z1.toFixed(0)} mm, r ${Math.max(0, r0).toFixed(0)}–${r1.toFixed(0)} mm`;
      }
      return;
    }
    const i = ev.target.dataset && ev.target.dataset.i;
    if (i === undefined) return hideTip();
    const g = D.rings[i];
    showTip(ev, `<b>${ringName(g)}</b><br>|z| ${g.z[0].toFixed(0)}–${g.z[1].toFixed(0)} mm, r ${g.r[0].toFixed(0)}–${g.r[1].toFixed(0)} mm<br>⟨|η|⟩ ${g.eta.toFixed(2)}, ${g.n.toLocaleString()} clean clusters<br>${metricSel.value}: <b>${fmt(mval[i])}</b>`);
  });
  map.addEventListener("pointerleave", hideTip);
  map.addEventListener("pointerup", (ev) => {
    if (!drag) return;
    const d = drag;
    drag = null;
    band.setAttribute("visibility", "hidden");
    document.getElementById("rp-dragtxt").textContent = "";
    if (d.moved) {
      const p = pt(ev);
      const x0 = Math.min(p.x, d.x), x1 = Math.max(p.x, d.x), y0 = Math.min(p.y, d.y), y1 = Math.max(p.y, d.y);
      const s = d.add ? new Set(sel) : new Set();
      rects.forEach((rc, i) => {
        const x = +rc.getAttribute("x"), y = +rc.getAttribute("y"), w = +rc.getAttribute("width"), h = +rc.getAttribute("height");
        if (x + w >= x0 && x <= x1 && y + h >= y0 && y <= y1) s.add(i);
      });
      if (s.size) setSel(s);
    } else if (d.target.dataset && d.target.dataset.i !== undefined) {
      const i = +d.target.dataset.i;
      if (d.add) { const s = new Set(sel); s.has(i) && s.size > 1 ? s.delete(i) : s.add(i); setSel(s); }
      else setSel(new Set([i]));
    }
  });
  const pick = (f) => setSel(new Set(D.rings.map((g, i) => (f(g) ? i : -1)).filter((i) => i >= 0)));
  document.getElementById("rp-all").onclick = () => pick(() => true);
  document.getElementById("rp-barrel").onclick = () => pick((g) => g.bec === 0);
  document.getElementById("rp-endcap").onclick = () => pick((g) => g.bec !== 0);
  const layerSel = document.getElementById("rp-layer");
  [...new Set(D.rings.map((g) => `${g.bec ? "endcap" : "barrel"} L${g.layer}`))].forEach((n) => layerSel.add(new Option(n, n)));
  layerSel.onchange = () => { if (layerSel.value) pick((g) => `${g.bec ? "endcap" : "barrel"} L${g.layer}` === layerSel.value); layerSel.value = ""; };
  document.getElementById("rp-eta-go").onclick = () => {
    const a = +document.getElementById("rp-eta0").value, b = +document.getElementById("rp-eta1").value;
    pick((g) => g.eta >= a && g.eta < b);
  };

  // ---- histograms ----
  const shown = new Set(D.methods.map((_, i) => i));
  const chips = document.getElementById("rp-chips");
  D.methods.forEach((n, m) => {
    const b = document.createElement("button");
    b.className = "rp-chip on";
    b.innerHTML = `<i style="background:${COLORS[m]}"></i>${n}`;
    b.onclick = () => { shown.has(m) ? shown.delete(m) : shown.add(m); b.classList.toggle("on"); drawHists(); };
    chips.appendChild(b);
  });
  let agg = null;
  function hist(svg, kind, k) {
    svg.innerHTML = "";
    const [lo, hi, n] = kind === "res" ? D.res_bins : D.pull_bins, w = (hi - lo) / n;
    const src = kind === "res" ? agg.res : agg.pull, nb = kind === "res" ? nres : npull;
    const VW = 460, VH = 230, l = 44, r = 8, t = 8, b = 34;
    svg.setAttribute("viewBox", `0 0 ${VW} ${VH}`);
    const curves = [...shown].map((m) => {
      const h = slice(src, nb, m * 2 + k), N = sum(h);
      return { m, y: Array.from(h.subarray(1, n + 1), (v) => (N ? v / (N * w) : 0)) };
    });
    const ys = curves.flatMap((c) => c.y).filter((v) => v > 0);
    if (!ys.length) return;
    const ymax = Math.max(...ys) * 3, ymin = Math.max(Math.min(...ys), ymax * 1e-5);
    const X = (x) => l + ((x - lo) / (hi - lo)) * (VW - l - r);
    const Y = (v) => t + (Math.log10(ymax) - Math.log10(Math.max(v, ymin))) / (Math.log10(ymax) - Math.log10(ymin)) * (VH - t - b);
    const ax = el("g", { class: "rp-axis" }, svg);
    for (let e = Math.ceil(Math.log10(ymin)); e <= Math.floor(Math.log10(ymax)); e++) {
      el("line", { x1: l, x2: VW - r, y1: Y(10 ** e), y2: Y(10 ** e), class: "rp-grid" }, ax);
      el("text", { x: l - 5, y: Y(10 ** e) + 4, "text-anchor": "end" }, ax).textContent = `${+(10 ** e).toPrecision(1)}`;
    }
    const step = kind === "res" ? 10 : 2;
    for (let x = lo; x <= hi + 1e-9; x += step) {
      el("line", { x1: X(x), x2: X(x), y1: VH - b, y2: VH - b + 4 }, ax);
      el("text", { x: X(x), y: VH - b + 16, "text-anchor": "middle" }, ax).textContent = x;
    }
    el("line", { x1: l, x2: VW - r, y1: VH - b, y2: VH - b }, ax);
    el("text", { x: (l + VW - r) / 2, y: VH - 3, "text-anchor": "middle" }, ax).textContent =
      `${kind === "res" ? "residual" : "pull"} ${k ? "y (η)" : "x (φ)"}${kind === "res" ? " [µm]" : ""}`;
    if (kind === "pull") {
      let d = "";
      for (let i = 0; i <= 120; i++) { const x = lo + (i / 120) * (hi - lo); d += `${i ? "L" : "M"}${X(x).toFixed(1)},${Y(Math.exp(-x * x / 2) / Math.sqrt(2 * Math.PI)).toFixed(1)}`; }
      el("path", { d, class: "rp-gauss" }, svg);
    }
    for (const c of curves) {
      let d = "";
      c.y.forEach((v, i) => { d += `${i ? "L" : "M"}${X(lo + i * w).toFixed(1)},${Y(v).toFixed(1)}H${X(lo + (i + 1) * w).toFixed(1)}`; });
      el("path", { d, fill: "none", stroke: COLORS[c.m], "stroke-width": 1.6 }, svg);
    }
    const cross = el("line", { y1: t, y2: VH - b, class: "rp-cross", visibility: "hidden" }, svg);
    const hit = el("rect", { x: l, y: t, width: VW - l - r, height: VH - t - b, fill: "transparent" }, svg);
    hit.addEventListener("pointermove", (ev) => {
      const p = svg.createSVGPoint(); p.x = ev.clientX; p.y = ev.clientY;
      const x = p.matrixTransform(svg.getScreenCTM().inverse()).x, i = Math.min(n - 1, Math.max(0, Math.floor((((x - l) / (VW - l - r)) * (hi - lo)) / w)));
      cross.setAttribute("x1", X(lo + (i + 0.5) * w)); cross.setAttribute("x2", X(lo + (i + 0.5) * w)); cross.setAttribute("visibility", "visible");
      showTip(ev, `<b>${(lo + i * w).toFixed(1)} … ${(lo + (i + 1) * w).toFixed(1)}</b>` + curves.map((c) => `<br><i style="background:${COLORS[c.m]}"></i>${D.methods[c.m]}: ${c.y[i].toPrecision(3)}`).join(""));
    });
    hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
  }
  function drawHists() {
    hist(document.getElementById("rp-resx"), "res", 0);
    hist(document.getElementById("rp-resy"), "res", 1);
    hist(document.getElementById("rp-pullx"), "pull", 0);
    hist(document.getElementById("rp-pully"), "pull", 1);
  }

  // ---- tables ----
  function tables() {
    const pos = position(agg), best = Math.min(...pos.map((o) => o.core0 + o.core1));
    const pairs = (o, a, b, d = 2) => `${fmt(o[a], d)} / ${fmt(o[b], d)}`;
    document.getElementById("rp-pos").innerHTML =
      `<thead><tr><th>Method</th><th class=n>core x / y [µm]</th><th class=n>pull core (own)</th><th class=n>pull rms (own)</th><th class=n>pull rms pitch/√12</th><th class=n>pull rms broad</th></tr></thead><tbody>` +
      pos.map((o, m) => `<tr${o.core0 + o.core1 === best ? ' class="rp-best"' : ""}><td><i style="background:${COLORS[m]}"></i>${o.name}</td><td class=n>${pairs(o, "core0", "core1")}</td>` +
        (o.best === "own" ? `<td class=n>${pairs(o, "pcore0", "pcore1")}</td><td class=n>${pairs(o, "rms0_own", "rms1_own")}</td>` : `<td class=n>–</td><td class=n>–</td>`) +
        `<td class=n>${pairs(o, "rms0_pitch/sqrt12", "rms1_pitch/sqrt12")}</td><td class=n>${pairs(o, "rms0_broad", "rms1_broad")}</td></tr>`).join("") + "</tbody>";
    const num = number(agg);
    document.getElementById("rp-num").innerHTML =
      `<thead><tr><th>Number network</th><th class=n>singles / multi</th><th class=n>AUC</th><th class=n>clean</th><th class=n>δ</th><th class=n>other single</th><th class=n>2-particle</th><th class=n>3+</th></tr></thead><tbody>` +
      num.map((o) => `<tr><td><i style="background:${NUMCOL[o.name]}"></i>${o.name}</td><td class=n>${o.single.toLocaleString()} / ${o.multi.toLocaleString()}</td><td class=n>${fmt(o.auc, 3)}</td>` +
        ["clean", "delta", "other", "2", "3+"].map((k) => `<td class=n>${fmt(o[k], 1)}</td>`).join("") + "</tr>").join("") + "</tbody>";
  }

  function update() {
    rects.forEach((rc, i) => rc.classList.toggle("sel", sel.has(i)));
    agg = aggregate(sel);
    const g = [...sel].map((i) => D.rings[i]), n = g.reduce((s, x) => s + x.n, 0);
    const etas = g.map((x) => x.eta);
    document.getElementById("rp-seltxt").textContent = sel.size === R ? `whole detector: ${R} rings, ${n.toLocaleString()} clean clusters` :
      `${sel.size} ring${sel.size > 1 ? "s" : ""}${sel.size === 1 ? ` (${ringName(g[0])})` : ""}, ⟨|η|⟩ ${Math.min(...etas).toFixed(2)}–${Math.max(...etas).toFixed(2)}, ${n.toLocaleString()} clean clusters`;
    tables();
    drawHists();
  }
  metricSel.value = "core y [µm]";
  fillWho();
  metricSel.onchange = () => { fillWho(); colourMap(); };
  whoSel.onchange = colourMap;
  colourMap();
  update();
  document.getElementById("rp-loading").remove();
})();
