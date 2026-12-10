#!/bin/bash
# One reco job per variant in run/dense-env/<tag>/<variant> (common/run.sh), Z' RDOs of input/.
# usage: run.sh <tag> <nthreads> <nevents> <variant>...
# legacy = Run 4 default (fast tracking); legacy_full = full legacy chain (the reference)
STUDY=dense-env
SPOTJOB=~/scripts/athena/acts-athena-ci/hybrid-calib/job.sh
: "${INPUT_RDO:=$(ls /home/astefl/source/acts/acts-athena-ci/run/dense-env/input/RDO.* | paste -sd,)}"; export INPUT_RDO
SEEDS="flags.Tracking.ITkActsPass.storeTrackSeeds=True"
TCS="from ActsConfig.ActsConfigFlags import PixelCalibrationStrategy;flags.Acts.PixelCalibrationStrategy=PixelCalibrationStrategy.TruthClusterSplitting"
ckf() { echo "cfg.getEventAlgo('ActsTrackFindingAlg').$1"; }
variant() { PRE="pass"; POST=; case $1 in
  legacy) PRE="from TrkConfig.TrkConfigFlags import TrackingComponent;flags.Tracking.recoChain=[TrackingComponent.AthenaChain]";;
  legacy_full) PRE="from TrkConfig.TrkConfigFlags import TrackingComponent;flags.Tracking.recoChain=[TrackingComponent.AthenaChain];flags.Tracking.doITkFastTracking=False";;
  acts) PRE="$SEEDS";;
  tcs) PRE="$SEEDS;$TCS";;
  tcs_b2) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[2])";;
  tcs_b3) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[3])";;
  tcs_sh) PRE="$SEEDS;$TCS"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_nostrip) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.useITkStripSeeding=False";;
  tcs_b2_sh) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[2]);$(ckf MaximumSharedHits=10)";;
  *) return 1;; esac; }
source ~/scripts/athena/acts-athena-ci/common/run.sh "$@"
