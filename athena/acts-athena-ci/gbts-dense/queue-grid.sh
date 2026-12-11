#!/bin/bash
# After the ttbar ambiguity cycles (TT_DONE in ttambi.log): rerun cycle 1 (overlapped by Z' jobs on 11.12), then the
# Z' triplet-seeder (GridTriplet) variants with the observer.
cd ~/scripts/athena/acts-athena-ci/gbts-dense
R=~/source/acts/acts-athena-ci/run/gbts-dense
until grep -q TT_DONE $R/ttambi.log; do sleep 60; done
export INPUT_RDO=$(ls ~/source/acts/acts-athena-ci/run/strip-angle/input/RDO.* | paste -sd,) PROD=1
../common/cycle.sh gbts-dense cpuambi 1 25 lutnomin_c60 lutnomin_c60_ambi lutnomin_c60_mrall_ambi lutnomin_c60_b2_ambi
unset INPUT_RDO PROD
VS="base_grid base_grid_ambi base_grid_b2_ambi base_grid_sh" PAR=4 ./zp.sh
echo QUEUE_DONE
