#!/bin/bash
# usage: train.sh <name> <extra args...>   (from ~/work/pixsplit-validation; detached, niced, ~8 cores)
cd "$(dirname "$0")"
name=$1; shift
# config files before run.yaml, --key=value overrides after it
CONFIGS=(); OVERRIDES=()
for a in "$@"; do case $a in --*=*) OVERRIDES+=("$a");; *) CONFIGS+=("$a");; esac; done
C=pixsplit/pixsplit/configs/itk
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 PYTHONPATH=$PWD/pixsplit
setsid nohup nice -n 10 .venv/bin/python pixsplit/pixsplit/main.py fit -c $C/data.yaml "${CONFIGS[@]}" \
  -c run.yaml "${OVERRIDES[@]}" --data.num_workers=4 --trainer.default_root_dir=runs/$name --name=$name > $name.log 2>&1 < /dev/null &
echo "started $name pid $!"
