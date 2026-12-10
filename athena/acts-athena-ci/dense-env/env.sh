#!/bin/bash
# Dense-environment study (Z' flat pT, no pile-up): nightly 2026-12-02T2100, build of athena-sh-main
export NIGHTLY_NAME=2026-12-02T2100
source /home/astefl/source/acts/acts-athena-ci/env.sh >/dev/null 2>&1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
BUILD_SRC=athena-sh-main; BUILD_DIR=athena-build-sh-main
