#!/bin/bash
# GBTS in dense jet cores: same nightly and build as dense-env (athena-sh-main with the truth observer patch)
export NIGHTLY_NAME=2026-12-02T2100
source /home/astefl/source/acts/acts-athena-ci/env.sh >/dev/null 2>&1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
BUILD_SRC=athena-sh-main; BUILD_DIR=athena-build-sh-main
