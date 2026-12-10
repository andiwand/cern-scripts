# pixsplit validation

Validates the pixsplit `dev` stack (https://gitlab.cern.ch/astefl/pixsplit) on the
clusters of the 2026-12-02 ITk pixel NN study. Note:
`atlas/tsi/notebook/2026-12-07_pixsplit-stack-validation.md` in the notes repo.

Runs on `acts-dev-rd-et` in `~/work/pixsplit-validation/`: `pixsplit/` (the repo),
`.venv` (uv, Python 3.11, the pinned versions, torch 2.0.1 CPU), `data/`, `runs/`.
Run Python with `-P` and `PYTHONPATH=$PWD/pixsplit`, since the repo checkout is
called `pixsplit` too.

| Script | Does |
| --- | --- |
| `convert.py` | study rows (`prep2/zp_*.npz`) → pixsplit h5, same selection, labels and split; `eval_*` fields for the evaluation |
| `convert_extra.py` | multi-particle clusters for the number network; global eta per cluster from the dump's module geometry |
| `clean_subset.py` | clean single-particle clusters only (analogue fit) |
| `run.yaml`, `train.sh` | CPU overlay; detached, niced training on about 8 cores |
| `validate.py` | positions per method (digital, centroid, analogue Athena / pixsplit, pos1 pixsplit / deployed), residuals and pulls per error model and region |
| `evaluate_number.py` | number network AUC and split fractions per region |
| `dump_constants.py` | Athena's analogue constants (COOL) and hash → (bec, layer) |
| `plot.py` | residual, pull, core-width and pull-width plots (SVG with real text, `currentColor` ink; PDF) |
| `rings.py` | module ring (\|bec\|, layer, \|eta_module\|) of every cluster, z/r extent per ring |
| `report_data.py` | per-ring histograms (residuals, pulls, pull², number scores) for the note's detector explorer |
| `report.js`, `report.py` | the explorer; `report.py` injects it and the data into the note HTML |
| `count_classes.py` | Z′ cluster population: 1 / 2 / 3+ particles, δ, no truth; all and on track (leading particle primary, pT > 1 GeV, \|η\| < 4) |
| `evaluate.py` | first, simpler evaluation (superseded by `validate.py`) |
| `loss_huber.yaml`, `loss_laplace.yaml` | overlays: `AnalogueCalibration` loss |
| `loss_curves.py`, `plot_curves.py` | training curves from the saved checkpoints (no logger ran): loss on a training subset and the validation set per epoch |
| `make_bundle.py` | selected models → `bundle/itk-pixel-nn-pixsplit-<date>/` (ONNX, ckpt, configs, analogue constant tables, `models.json`) |

```bash
python convert.py ~/source/acts/acts-athena-ci/run/nn-delta/prep2 data
python convert_extra.py ~/source/acts/acts-athena-ci/run/nn-delta/prep2 ~/source/acts/acts-athena-ci/run/nn-delta/sim data
python clean_subset.py data/train data/train_clean
C=pixsplit/pixsplit/configs/itk
# full statistics (selected models); at most 3 such runs at once on acts-dev-rd-et (memory)
./train.sh pos1_full -c $C/1pos.yaml -c $C/v2/recipe.yaml -c $C/v2/pathlen.yaml --data.num_train=3800000
./train.sh analogue_huber -c $C/baselines/analogue.yaml -c loss_huber.yaml --data.train_dir=data/train_clean --data.num_train=3700000
./train.sh number_full -c $C/number.yaml -c $C/v2/recipe.yaml -c $C/v2/pathlen.yaml -c $C/v2/pathlen_number.yaml \
  --data.train_dir=data/num_train --data.val_dir=data/num_test --data.num_train=3921370   # all clusters, no singles subsampling
./train.sh pos2 -c $C/2pos.yaml -c $C/v2/recipe.yaml -c $C/v2/pathlen.yaml --data.train_dir=data/multi/train \
  --data.val_dir=data/multi/test --data.test_dir=data/multi/test --data.num_train=24000 --data.num_val=5500
# pos3 likewise: 3pos.yaml, --data.num_train=7000 --data.num_val=1700
# resume: --ckpt_path=runs/<name>/<name>_<stamp>/epoch_XXXX_step_N/epoch=N.ckpt (a --model.* override crashes the CLI: use a YAML overlay as loss_huber.yaml)
PYTHONPATH=$PWD/pixsplit python -P -m pixsplit.export.onnx --ckpt_path <ckpt> --tolerance 1e-4
PYTHONPATH=$PWD/pixsplit python -P validate.py data <prep2> --pos1 <model_athena.onnx> --analogue <ckpt> --out validation
python evaluate_number.py data --number <model_athena.onnx> --out number.json --scores number_scores.npz
python plot.py validation
python rings.py ~/source/acts/acts-athena-ci/run/nn-delta/sim data
python report_data.py data validation number_scores.npz report_data.json
python report.py <note>.html report_data.json   # locally
PYTHONPATH=$PWD/pixsplit python -P loss_curves.py curves/pos2.json 24000 pos2   # per run; pos1: ... 100000 pos1_full pos1_full_r
python plot_curves.py curves <note companion folder>
PYTHONPATH=$PWD/pixsplit python -P make_bundle.py bundle/itk-pixel-nn-pixsplit-<date>   # run/epoch choice inside
```

`data/num_{train,test}` are symlinks to `train`/`test` and `multi/{train,test}`.
`dump_constants.py` needs `asetup Athena,main,latest,gcc15`.
