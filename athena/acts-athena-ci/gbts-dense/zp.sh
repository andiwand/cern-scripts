#!/bin/bash
# Z' 1000 events with the truth observer for every variant, then the per-particle records and the GBTS / CKF analysis
cd ~/scripts/athena/acts-athena-ci/gbts-dense; G=$PWD
R=~/source/acts/acts-athena-ci/run/gbts-dense/zp; DE=~/scripts/athena/acts-athena-ci/dense-env
VS="${VS:-base noclone noclone_ps clone75 gate noml tau novalid loose}"
OBS=1 PAR=${PAR:-5} ./run.sh zp 12 1000 $VS
source ../common/runenv.sh gbts-dense >/dev/null 2>&1
for v in $VS; do ( cd $R/$v && python3 $DE/scan.py . >scan.log 2>&1 && python3 $DE/uidmap.py . >uidmap.log 2>&1 ) & done; wait
L=~/source/acts/acts-athena-ci/run/dense-env/r2/legacy_full
for v in $VS; do ( cd $R/$v && python3 $G/gbtsreach.py . $L $DE/ckfdiag.py > gbtsreach.txt 2>&1; \
  python3 $DE/ckfdiag.py . $L > ckfdiag.txt 2>&1; python3 $DE/fakes.py . > fakes.txt 2>&1; \
  python3 $G/gaphits.py . $L $DE/ckfdiag.py > gaphits.txt 2>&1 ) & done; wait
echo ZP_DONE
