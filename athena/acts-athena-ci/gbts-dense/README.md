# gbts-dense

GBTS in dense jet cores: which GBTS cuts lose the seeds of close-by particles, a configuration scan on the Z' core
(truth observer of `dense-env`) and the efficiency / CPU cost on ttbar mu = 200. Note:
`atlas/tsi/notebook/2026-12-11_gbts-dense-core-seeding.md` in the notes repo.

| script | does |
|---|---|
| `env.sh` | nightly 2026-12-02T2100, build `athena-build-sh-main` (with the `dense-env` observer patch) |
| `run.sh <tag> <nt> <nev> <variant>...` | GBTS variants via postExec on `ActsPixelSeedingAlg.SeedTool` / `ActsStripSeedingAlg.SeedTool`: `base`, `gate`, `tau`, `novalid`, `noml` (cluster-length table off), `lutnomin` (table without the lower slope bound, from `run/gbts-dense/lut/`), `c50`, `clone75`, `noclone`, `noclone_ps`, combinations, `loose`; CKF suffixes on any variant: `_nofos` stay-on-seed off, `_b2` branching, `_sh` shared hits <= 10; `OBS=1` truth observer, `PROD=1` production config |
| `zp.sh` | Z' 1000 events per variant with the observer, then `dense-env` `scan.py`, `uidmap.py`, `ckfdiag.py` and `gbtsreach.py` |
| `tt.sh` | ttbar mu = 200 (`strip-angle/input`, RUN4-03-00-01): MT efficiency (`common/pairedeff.py --pu`), fakes, serial CPU cycles (`common/cycle.sh`) |
| `gbtsreach.py <obs dir> <legacy dir> <ckfdiag.py>` | core particles by pixel layers with an own cluster (clean / merged) vs pure and matched pixel seeds |
| `gaphits.py <obs dir> <legacy dir> <ckfdiag.py>` | gap particles: legacy track hits and match probability (`linked.npz`) vs own pixel clusters vs the ACTS candidate's own / foreign clusters |
| `summary.py <run dir> <variant>...` | one row per Z' variant: pure pixel seed, core and overall efficiency, fakes, seeds per event |
| `cpu.py <cpu dir> <variant>...` | serial CPU per algorithm, paired per cycle |
| `mtcpu.py <run dir> <variant>...` | per-algorithm time of MT jobs (indicative) |

The table without the lower slope bound: `awk '{printf "%s 0.000 %s %s %s\n", $1, $3, ($4<0?$4:"0.00"), $5}'` on
`gbts_ml_pixel_barrel_loose.lut`.
