#!/bin/bash
# Z' flat-pT HITS (800030, e8481_s4494, RUN4-04) -> RDO, no pile-up, same seeds as the pixel NN study (nn-delta/simchunk.sh).
# usage: digi.sh <file 1-3> <first chunk> <last chunk>   (chunk = 50 events) -> run/dense-env/input/RDO.zp_<n>.pool.root
B=/home/astefl/source/acts/acts-athena-ci
H=$B/run/nn-delta/zp_hits/HITS.43777476._00000$1.pool.root.1
O=$B/run/dense-env/input; mkdir -p $O
one() {
  local i=$1 skip=$(( $1 * 50 )) tag=zp_$(( ($f - 1) * 20 + $1 ))
  [ -f $O/RDO.$tag.pool.root ] && return
  local d=$O/work/$tag; mkdir -p $d && cd $d
  source ~/scripts/athena/acts-athena-ci/common/runenv.sh dense-env >/dev/null 2>&1
  local C=$(python -c "from AthenaConfiguration.TestDefaults import defaultConditionsTags; print(defaultConditionsTags.RUN4_MC)")
  Digi_tf.py --conditionsTag default:$C --digiSeedOffset1 $((skip+7)) --digiSeedOffset2 $((skip+11)) --inputHITSFile $H \
    --jobNumber 1 --skipEvents $skip --maxEvents 50 --outputRDOFile RDO.pool.root \
    --preInclude "HITtoRDO:Campaigns.MC23PhaseIINoPileUp" > digi.log 2>&1 \
    && mv RDO.pool.root $O/RDO.$tag.pool.root && echo "$tag ok" || echo "$tag FAILED"
}
f=$1; export -f one; export f H O B
seq $2 $3 | xargs -P ${PAR:-10} -I{} nice -n 19 bash -c 'one {}'
