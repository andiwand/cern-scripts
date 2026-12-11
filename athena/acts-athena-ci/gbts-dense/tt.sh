#!/bin/bash
# ttbar mu=200 (full PU truth), production configuration: efficiency and fakes per variant (MT), then serial CPU cycles
# env: VS (first = reference), TAG (run dir and output prefix, default tt), CTAG (CPU cycle dir, default cpu)
cd ~/scripts/athena/acts-athena-ci/gbts-dense
A=~/source/acts/acts-athena-ci; R=$A/run/gbts-dense; C=../common
export INPUT_RDO=$(ls $A/run/strip-angle/input/RDO.* | paste -sd,) PROD=1
VS="${VS:-base lutnomin noml lutnomin_c60}"
T=${TAG:-tt}; CT=${CTAG:-cpu}
PAR=${PAR:-3} ./run.sh $T 16 -1 $VS
( source $C/runenv.sh gbts-dense >/dev/null 2>&1
  args=; for v in $VS; do args="$args $v=$R/$T/$v"; done
  python3 $C/pairedeff.py --pu $args > $R/$T-eff.txt 2>&1 &
  python3 $C/fakes.py $(for v in $VS; do echo $R/$T/$v; done) > $R/$T-fakes.txt 2>&1 & wait )
$C/cycle.sh gbts-dense $CT ${NCYC:-5} 25 $VS
echo TT_DONE
