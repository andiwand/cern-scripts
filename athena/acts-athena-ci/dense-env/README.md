# dense-env

Track reconstruction in dense jets, Z' flat pT (800030, RUN4-04-00-00), no pile-up: legacy vs ACTS, seeding vs
finding, truth cluster splitting, CKF branching, shared hits, strip seeding. Note:
`atlas/tsi/notebook/2026-12-10_dense-environment-tracking.md` in the notes repo.

| script | does |
|---|---|
| `env.sh` | nightly 2026-12-02T2100, build `athena-build-sh-main` |
| `digi.sh <file> <first> <last>` | Z' HITS -> RDO in chunks of 50 events (same seeds as `nn-delta/simchunk.sh`) |
| `run.sh <tag> <nt> <nev> <variant>...` | reco variants: `legacy_full` (reference), `legacy` (fast tracking, the Run 4 default), `acts`, `tcs` (truth cluster splitting), `tcs_nostrip`, `tcs_b2`, `tcs_b3`, `tcs_sh`, `tcs_b2_sh`, `tcs_noskip`, `tcs_nofos`, `tcs_px1`, `tcs_h2`, `tcs_leg`, `tcs_loose`, `tcs_*_sh` (with shared hits <= 10); ACTS variants store seeds as track particles |
| `scan.py <dir>` | AOD -> per-particle record (`particles.npz`): density, matched pixel/strip seeds, best track, duplicates |
| `jets.py <dir>` | truth anti-kt R = 0.4 jets (fastjet via PyROOT), nearest jet per particle (`jets.npz`) |
| `summary.py <run> <variant>...` | tables vs nearest-neighbour dR and pT, paired vs the first variant |
| `jetbins.py <run> <truth variant> <variant>...` | efficiency vs truth-jet pT as in IDTR-2023-01 (`jetbins.json`) |
| `figures.py jetbins.json <out>` | SVG figures (standalone and inline for the page) |
| `ancestry.py <dir>` | b/c-hadron ancestry of every particle and the Z′ decay (`ancestry.npz`) |
| `linked.py <dir>` | best track linked to each particle at any match probability, with hits, holes, outliers (`linked.npz`) |
| `fakes.py <dir>` | number of tracks and of tracks with match probability <= 0.5 |
| `variants.py <run>` | core efficiency per variant by production radius |
| `lost.py <run>` | seeded core particles: found, linked with prob <= 0.5, no linked track |
| `rec.py <run>` | particles recovered by loose selection: which default cut their tracks fail |
| `uidmap.py <dir>` | (event, truth index, uid) of the particle selection, to join the observer dump |
| `ckfdiag.py <obs dir> <legacy dir>` | from the observer dump: fate of each core particle's best matched seed, the particle's pixel clusters vs CKF state, gap by cause (`gap.json`) |
| `seedpurity.py`, `pixelpickup.py` | seed purity and space-point composition; pixel-cluster pickup by seed purity |
| `gapfig.py gap.json <out>` | SVG of the gap by cause |
| `observer/` | `TruthTrackObserverTool` (ITrackObserverTool with truth) and the Athena patch that includes it and observes the second CKF pass; variant `tcs_obs` |
| `flavour.py <run>` | core efficiency by origin (b, c, prompt) and by Z′ decay, legacy vs ACTS |
| `page.py` | note HTML from the markdown sections, figures and tables |

Runs on `acts-dev-rd-et`; output in `$ACI_BASE/run/dense-env/<tag>/<variant>`.
