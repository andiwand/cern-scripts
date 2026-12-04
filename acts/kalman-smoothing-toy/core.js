const KS = (() => {
  // small dense matrices as arrays of rows; vectors are n x 1 matrices
  const zeros = (r, c) => Array.from({ length: r }, () => new Array(c).fill(0));
  const eye = n => zeros(n, n).map((row, i) => (row[i] = 1, row));
  const mm = (a, b) => a.map(r => b[0].map((_, j) => r.reduce((s, v, k) => s + v * b[k][j], 0)));
  const mul = (...ms) => ms.reduce(mm);
  const tr = a => a[0].map((_, j) => a.map(r => r[j]));
  const add = (a, b) => a.map((r, i) => r.map((v, j) => v + b[i][j]));
  const sub = (a, b) => a.map((r, i) => r.map((v, j) => v - b[i][j]));
  const inv = a => {
    const n = a.length, m = a.map((r, i) => [...r, ...eye(n)[i]]);
    for (let c = 0; c < n; c++) {
      let p = c;
      for (let r = c + 1; r < n; r++) if (Math.abs(m[r][c]) > Math.abs(m[p][c])) p = r;
      [m[c], m[p]] = [m[p], m[c]];
      const d = m[c][c];
      for (let j = 0; j < 2 * n; j++) m[c][j] /= d;
      for (let r = 0; r < n; r++) if (r !== c) {
        const f = m[r][c];
        if (f !== 0) for (let j = 0; j < 2 * n; j++) m[r][j] -= f * m[c][j];
      }
    }
    return m.map(r => r.slice(n));
  };

  // Kalman filter. model: {F, Q, H, V}; pred0: {x, P} predicted state of the
  // first state; m[k]: measurement value; use[k]: measurement enters the fit
  function filter(model, pred0, m, use) {
    const { F, Q, H, V } = model, n = m.length, f = [];
    for (let k = 0; k < n; k++) {
      const xp = k === 0 ? pred0.x : mm(F, f[k - 1].xf);
      const Pp = k === 0 ? pred0.P : add(mul(F, f[k - 1].Pf, tr(F)), Q);
      f.push(update(model, xp, Pp, m[k], use[k]));
    }
    return f;
  }
  function update(model, xp, Pp, mk, used) {
    const { H, V } = model;
    const r = sub([[mk]], mm(H, xp));
    const Sinv = inv(add(mul(H, Pp, tr(H)), V));
    const K = mul(Pp, tr(H), Sinv);
    const chi2 = mul(tr(r), Sinv, r)[0][0];
    const st = { xp, Pp, r, Sinv, K, chi2, used };
    st.xf = used ? add(xp, mm(K, r)) : xp;
    st.Pf = used ? sub(Pp, mul(K, H, Pp)) : Pp;
    return st;
  }

  // Rauch-Tung-Striebel smoother: one inverse of Pp per state
  function rts(model, f) {
    const { F } = model, n = f.length, s = new Array(n);
    s[n - 1] = { x: f[n - 1].xf, P: f[n - 1].Pf };
    for (let k = n - 2; k >= 0; k--) {
      const G = mul(f[k].Pf, tr(F), inv(f[k + 1].Pp));
      s[k] = {
        x: add(f[k].xf, mm(G, sub(s[k + 1].x, f[k + 1].xp))),
        P: add(f[k].Pf, mul(G, sub(s[k + 1].P, f[k + 1].Pp), tr(G))),
      };
    }
    return s;
  }

  // modified Bryson-Frazier smoother: no inverse beyond S^-1 of the filter
  function mbf(model, f) {
    const { F, H } = model, n = f.length, s = new Array(n), d = H[0].length;
    let L = zeros(d, d), l = zeros(d, 1);
    for (let k = n - 1; k >= 0; k--) {
      s[k] = { x: sub(f[k].xf, mm(f[k].Pf, l)), P: sub(f[k].Pf, mul(f[k].Pf, L, f[k].Pf)), l, L };
      if (k === 0) break;
      if (f[k].used) {
        const C = sub(eye(d), mm(f[k].K, H));
        L = add(mul(tr(H), f[k].Sinv, H), mul(tr(C), L, C));
        l = add(mul(tr(H), f[k].Sinv, f[k].r).map(r => [-r[0]]), mm(tr(C), l));
      }
      L = mul(tr(F), L, F);
      l = mm(tr(F), l);
    }
    return s;
  }

  // acts#6524: run the filter again on the stored trajectory with some
  // measurements turned into outliers. Uses the stored predicted and filtered
  // states and the jacobian F; the process noise Q is not needed.
  function refilter(model, f, m, use) {
    const { F } = model, n = f.length, g = [];
    let first = 0;
    while (first < n && use[first] === f[first].used) first++;
    for (let k = 0; k < n; k++) {
      if (k < first) { g.push(f[k]); continue; }
      let xp = f[k].xp, Pp = f[k].Pp;
      if (k > first) {
        xp = add(xp, mm(F, sub(g[k - 1].xf, f[k - 1].xf)));
        Pp = add(Pp, mul(F, sub(g[k - 1].Pf, f[k - 1].Pf), tr(F)));
      }
      g.push(update(model, xp, Pp, m[k], use[k]));
    }
    return g;
  }

  const addTo = (st, t, u, W) => ({ x: add(st.x, mm(t, u)), P: add(st.P, mul(t, W, tr(t))) });

  // condition the smoothed states after node k on a change (u, W) of a
  // variable the filtered node depends on with sensitivity df
  function conditionAfter(model, f, s, k, df, u, W) {
    const { F, H } = model, n = f.length, sw = [];
    let prev = df;
    for (let j = k + 1; j < n; j++) {
      const dp = mm(F, prev);
      const e = { df: dp, hsh: null };
      if (f[j].used) {
        e.df = sub(dp, mul(f[j].K, H, dp));
        e.hsh = mul(tr(H), f[j].Sinv, H, dp);
      }
      sw[j] = e;
      prev = e.df;
    }
    let psi = zeros(df.length, df[0].length);
    for (let j = n - 1; j > k; j--) {
      s[j] = addTo(s[j], sub(sw[j].df, mm(f[j].Pf, psi)), u, W);
      let pt = psi;
      if (f[j].used) pt = sub(add(psi, sw[j].hsh), mul(tr(H), tr(f[j].K), psi));
      psi = mm(tr(F), pt);
    }
  }

  // condition the smoothed states before node k on its change dx = G u,
  // lambda = Pp_k^-1 G
  function conditionBefore(model, f, s, k, lambda, u, W) {
    const { F, H } = model;
    for (let j = k; j >= 1; j--) {
      lambda = mm(tr(F), lambda);
      s[j - 1] = addTo(s[j - 1], mm(f[j - 1].Pf, lambda), u, W);
      if (j > 1 && f[j - 1].used) lambda = sub(lambda, mul(tr(H), tr(f[j - 1].K), lambda));
    }
  }

  // acts#6525: remove the information (h, r, V) on state k from the smoothed
  // states. r is the residual against the smoothed state.
  function removeInformation(model, f, sIn, k, h, r, V) {
    const s = sIn.map(e => ({ x: e.x, P: e.P }));
    const Ps = s[k].P, Pp = f[k].Pp;
    const Rinv = inv(sub(V, mul(h, Ps, tr(h))));
    const u = mm(Rinv, r).map(row => [-row[0]]);
    const psh = mm(Ps, tr(h));
    let df = mm(Pp, tr(h));
    if (f[k].used) df = sub(df, mul(f[k].K, model.H, df));
    conditionAfter(model, f, s, k, df, u, Rinv);
    if (k > 0) conditionBefore(model, f, s, k, mm(inv(Pp), psh), u, Rinv);
    s[k] = addTo(s[k], psh, u, Rinv);
    return { s, chi2: mul(tr(r), Rinv, r)[0][0] };
  }
  const rejectByInformation = (model, f, s, m, k) =>
    removeInformation(model, f, s, k, model.H, sub([[m[k]]], mm(model.H, s[k].x)), model.V);
  // params: indices of the parameters whose prior is removed (default: all)
  const removePrior = (model, f, s, params) => {
    const d = f[0].xp.length, h = (params || [...Array(d).keys()]).map(i => eye(d)[i]);
    return removeInformation(model, f, s, 0, h, mm(h, sub(f[0].xp, s[0].x)), mul(h, f[0].Pp, tr(h)));
  };

  // two-way join. Tracklet A is filtered from layer sIdx outwards with the
  // prior priorA and smoothed. Tracklet B is filtered from A's smoothed shared
  // state inwards. Returns the joined smoothed states per layer.
  function join(model, priorA, m, use, sIdx) {
    const { F, Q } = model, n = m.length;
    const fA = filter(model, priorA, m.slice(sIdx), use.slice(sIdx));
    const sA = mbf(model, fA).map(e => ({ x: e.x, P: e.P }));
    const aloneA = sA.map(e => ({ x: e.x, P: e.P }));
    const Fb = inv(F), back = { ...model, F: Fb, Q: mul(Fb, Q, tr(Fb)) };
    const prior = sA[0];
    const pred0 = { x: mm(Fb, prior.x), P: add(mul(Fb, prior.P, tr(Fb)), back.Q) };
    const idx = [...Array(sIdx).keys()].reverse();
    const fB = filter(back, pred0, idx.map(i => m[i]), idx.map(i => use[i]));
    const sB = mbf(back, fB);
    // one smoothing step from B's first state onto the shared state
    const G = mul(prior.P, tr(Fb), inv(fB[0].Pp));
    const shared = {
      x: add(prior.x, mm(G, sub(sB[0].x, fB[0].xp))),
      P: add(prior.P, mul(G, sub(sB[0].P, fB[0].Pp), tr(G))),
    };
    // condition A on the new shared state
    const Z = mm(fA[0].Pp, inv(prior.P));
    const u = mm(Z, sub(shared.x, prior.x));
    const W = mul(Z, sub(shared.P, prior.P), tr(Z));
    let df = eye(2);
    if (fA[0].used) df = sub(df, mm(fA[0].K, model.H));
    conditionAfter(model, fA, sA, 0, df, u, W);
    sA[0] = shared;
    const out = new Array(n), alone = new Array(n).fill(null);
    idx.forEach((layer, j) => { out[layer] = { x: sB[j].x, P: sB[j].P }; });
    sA.forEach((e, j) => { out[sIdx + j] = e; alone[sIdx + j] = aloneA[j]; });
    return { joined: out, alone };
  }

  // reference: least squares over all states at once, independent of the filter
  function batch(model, m, use, prior, priorLayer) {
    const { F, Q, H, V } = model, n = m.length, d = F.length, N = n * d;
    const A = zeros(N, N), b = zeros(N, 1);
    const put = (J, w, y, off) => {
      // adds (y - J x)^T w (y - J x) for the unknowns starting at offset off
      const JtW = mm(tr(J), w), JtWJ = mm(JtW, J), JtWy = mm(JtW, y);
      for (let i = 0; i < J[0].length; i++) {
        b[off + i][0] += JtWy[i][0];
        for (let j = 0; j < J[0].length; j++) A[off + i][off + j] += JtWJ[i][j];
      }
    };
    for (let k = 0; k < n; k++) if (use[k]) put(H, inv(V), [[m[k]]], k * d);
    const Qi = inv(Q);
    for (let k = 1; k < n; k++) {
      const J = F.map(r => r.map(v => -v)).map((r, i) => [...r, ...eye(d)[i]]);
      put(J, Qi, zeros(d, 1), (k - 1) * d);
    }
    if (prior) put(eye(d), prior.W || inv(prior.P), prior.x, priorLayer * d);
    const C = inv(A), X = mm(C, b), s = [];
    for (let k = 0; k < n; k++) {
      s.push({
        x: X.slice(k * d, k * d + d),
        P: C.slice(k * d, k * d + d).map(r => r.slice(k * d, k * d + d)),
      });
    }
    let chi2 = 0;
    for (let k = 0; k < n; k++) if (use[k]) chi2 += (m[k] - mm(H, s[k].x)[0][0]) ** 2 / V[0][0];
    for (let k = 1; k < n; k++) {
      const e = sub(s[k].x, mm(F, s[k - 1].x));
      chi2 += mul(tr(e), Qi, e)[0][0];
    }
    if (prior) {
      const e = sub(s[priorLayer].x, prior.x);
      chi2 += mul(tr(e), prior.W || inv(prior.P), e)[0][0];
    }
    return { s, chi2 };
  }

  const chi2 = f => f.reduce((a, st) => a + (st.used ? st.chi2 : 0), 0);
  const maxDiff = (a, b) => {
    let d = 0;
    a.forEach((e, k) => {
      if (!e || !b[k]) return;
      e.x.forEach((r, i) => { d = Math.max(d, Math.abs(r[0] - b[k].x[i][0])); });
      e.P.forEach((r, i) => r.forEach((v, j) => { d = Math.max(d, Math.abs(v - b[k].P[i][j])); }));
    });
    return d;
  };

  return { filter, rts, mbf, refilter, rejectByInformation, removePrior, join, batch, chi2, maxDiff, inv, mm, mul, tr, add, sub, eye };
})();
if (typeof module !== 'undefined') module.exports = KS;
