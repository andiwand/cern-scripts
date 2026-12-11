#!/bin/bash
# ttbar mu=200 (full PU truth), production configuration: efficiency and fakes per variant (MT), then serial CPU cycles
cd ~/scripts/athena/acts-athena-ci/gbts-dense
A=~/source/acts/acts-athena-ci; R=$A/run/gbts-dense; C=../common
export INPUT_RDO=$(ls $A/run/strip-angle/input/RDO.* | paste -sd,) PROD=1
VS="${VS:-base lutnomin noml lutnomin_c60}"
PAR=${PAR:-3} ./run.sh tt 16 -1 $VS
( source $C/runenv.sh gbts-dense >/dev/null 2>&1
  args=; for v in $VS; do args="$args $v=$R/tt/$v"; done
  python3 $C/pairedeff.py --pu $args > $R/tt-eff.txt 2>&1 &
  python3 $C/fakes.py $(for v in $VS; do echo $R/tt/$v; done) > $R/tt-fakes.txt 2>&1 & wait )
$C/cycle.sh gbts-dense cpu ${NCYC:-5} 25 $VS
echo TT_DONE
