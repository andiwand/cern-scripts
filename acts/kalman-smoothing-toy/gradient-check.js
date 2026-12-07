const KS = require('./core.js');
const dz = 1, th = 0.03, sig = 0.05;
const model = { F: [[1, dz], [0, 1]], Q: [[th*th/3, th*th/2], [th*th/2, th*th]], H: [[1, 0]], V: [[sig*sig]] };
let seed = 7; const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
const n = 9, m = []; for (let k = 0; k < n; k++) m.push(0.1 + 0.08 * k + sig * gauss() + (k === 5 ? 0.35 : 0));
const f = KS.filter(model, { x: [[0], [0.2]], P: [[0.04, 0], [0, 0.0009]] }, m, m.map(() => true));
const s = KS.mbf(model, f);
// J_k as a function of x^f_k, gains fixed
const J = (k, xf) => { let x = xf, J = 0; for (let j = k + 1; j < n; j++) { const xp = KS.mm(model.F, x); const r = m[j] - xp[0][0];
  J += 0.5 * r * r * f[j].Sinv[0][0]; x = KS.add(xp, KS.mm(f[j].K, [[r]])); } return J; };
let worst = 0, worstH = 0;
for (let k = 0; k < n - 1; k++) for (let i = 0; i < 2; i++) {
  const e = 1e-6, xp = f[k].xf.map((r, a) => [r[0] + (a === i ? e : 0)]), xm = f[k].xf.map((r, a) => [r[0] - (a === i ? e : 0)]);
  const g = (J(k, xp) - J(k, xm)) / (2 * e);
  worst = Math.max(worst, Math.abs(g - s[k].l[i][0]) / Math.max(1, Math.abs(g)));
  const h = (J(k, xp) - 2 * J(k, f[k].xf) + J(k, xm)) / (e * e);
  worstH = Math.max(worstH, Math.abs(h - s[k].L[i][i]) / Math.max(1, Math.abs(h)));
}
console.log('max rel diff gradient vs lambda^f', worst, ' hessian diag vs Lambda^f', worstH);
