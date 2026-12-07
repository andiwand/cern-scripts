# Kalman smoothing toy

Toy for the note `acts/notebook/2026-12-04_kalman-smoothing-conditioning-removal.md`
in the notes repo: straight-line track, state (position, slope), nine layers.

- `core.js`: Kalman filter, RTS and MBF smoother, refiltering with outliers
  (acts#6524), information removal for a measurement and for the prior
  (acts#6525), tracklet join by conditioning, and a least-squares fit over all
  states as reference. The note's HTML page embeds this file.
- `test.js`: compares every shortcut with the reference. Run `node test.js`.
- `gradient-check.js`: finite-difference check that the MBF $\lambda^f_k$ is
  the gradient of the later $\chi^2$ with the filter gains fixed, and
  $\Lambda^f_k$ its second derivative. Run `node gradient-check.js`.
