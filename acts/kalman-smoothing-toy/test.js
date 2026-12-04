const KS = require('./core.js');
const dz = 1, th = 0.03, sig = 0.05;
const model = {
  F: [[1, dz], [0, 1]],
  Q: [[th * th * dz * dz / 3, th * th * dz / 2], [th * th * dz / 2, th * th]],
  H: [[1, 0]], V: [[sig * sig]],
};
let seed = 7;
const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
const n = 9, m = [];
for (let k = 0; k < n; k++) m.push(0.1 + 0.08 * k + sig * gauss() + (k === 5 ? 0.35 : 0));
const all = m.map(() => true);
const prior = { x: [[0.0], [0.2]], P: [[0.04, 0], [0, 0.0009]] };

const f = KS.filter(model, prior, m, all);
const sR = KS.rts(model, f), sM = KS.mbf(model, f);
const ref = KS.batch(model, m, all, prior, 0);
console.log('RTS - MBF            ', KS.maxDiff(sR, sM));
console.log('MBF - batch          ', KS.maxDiff(sM, ref.s), 'chi2', KS.chi2(f), ref.chi2);

// reject two measurements by refiltering (6524)
const use = all.slice(); use[5] = false; use[2] = false;
const g = KS.refilter(model, f, m, use);
const sG = KS.mbf(model, g);
const ref2 = KS.batch(model, m, use, prior, 0);
console.log('refilter - batch     ', KS.maxDiff(sG, ref2.s), 'chi2', KS.chi2(g), ref2.chi2);
console.log('refilter - new filter', KS.maxDiff(g.map(e => ({ x: e.xf, P: e.Pf })), KS.filter(model, prior, m, use).map(e => ({ x: e.xf, P: e.Pf }))));

// reject one by information removal (6525)
const use1 = all.slice(); use1[5] = false;
const ri = KS.rejectByInformation(model, f, sM, m, 5);
const ref3 = KS.batch(model, m, use1, prior, 0);
console.log('info removal - batch ', KS.maxDiff(ri.s, ref3.s), 'chi2 drop', ri.chi2, ref.chi2 - ref3.chi2);
const ri0 = KS.rejectByInformation(model, f, sM, m, 0);
const use0 = all.slice(); use0[0] = false;
console.log('info removal k=0     ', KS.maxDiff(ri0.s, KS.batch(model, m, use0, prior, 0).s));
// second removal on stale history: not exact
const ri2 = KS.rejectByInformation(model, f, ri.s, m, 2);
console.log('second removal (stale)', KS.maxDiff(ri2.s, ref2.s));

// remove prior
const rp = KS.removePrior(model, f, sM);
const ref4 = KS.batch(model, m, all, null, 0);
console.log('prior removal - batch', KS.maxDiff(rp.s, ref4.s), 'chi2 drop', rp.chi2, ref.chi2 - ref4.chi2);

// remove the prior of the slope only: the position keeps its prior, conditional on the slope
const h = [[0, 1]];
const priorC = { x: [[0.0], [0.2]], P: [[0.04, 0.003], [0.003, 0.0009]] };
const fC = KS.filter(model, priorC, m, all), sC = KS.mbf(model, fC);
const WC = KS.sub(KS.inv(priorC.P), KS.mul(KS.tr(h), KS.inv(KS.mul(h, priorC.P, KS.tr(h))), h));
const rpS = KS.removePrior(model, fC, sC, [1]);
const refS = KS.batch(model, m, all, { x: priorC.x, W: WC }, 0);
console.log('slope prior removal  ', KS.maxDiff(rpS.s, refS.s), 'chi2 drop', rpS.chi2, KS.chi2(fC) - refS.chi2);

// join
const priorA = { x: [[0.4], [0.1]], P: [[1, 0], [0, 0.01]] };
const j = KS.join(model, priorA, m, all, 4);
const ref5 = KS.batch(model, m, all, priorA, 4);
console.log('join - batch         ', KS.maxDiff(j.joined, ref5.s));
