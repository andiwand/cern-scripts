#!/bin/bash
# One reco job per variant in run/dense-env/<tag>/<variant> (common/run.sh), Z' RDOs of input/.
# usage: run.sh <tag> <nthreads> <nevents> <variant>...
# legacy = Run 4 default (fast tracking); legacy_full = full legacy chain (the reference)
STUDY=dense-env
SPOTJOB=~/scripts/athena/acts-athena-ci/hybrid-calib/job.sh
: "${INPUT_RDO:=$(ls /home/astefl/source/acts/acts-athena-ci/run/dense-env/input/RDO.* | paste -sd,)}"; export INPUT_RDO
SEEDS="flags.Tracking.ITkActsPass.storeTrackSeeds=True"
TCS="from ActsConfig.ActsConfigFlags import PixelCalibrationStrategy;flags.Acts.PixelCalibrationStrategy=PixelCalibrationStrategy.TruthClusterSplitting"
LOOSE="flags.Tracking.ITkActsPass.minClusters=[7];flags.Tracking.ITkActsPass.maxHoles=[3];flags.Tracking.ITkActsPass.maxOutliers=[3];flags.Tracking.ITkActsPass.minPixel=[0]"
ckf() { echo "cfg.getEventAlgo('ActsTrackFindingAlg').$1"; }
variant() { PRE="pass"; POST=; case $1 in
  legacy) PRE="from TrkConfig.TrkConfigFlags import TrackingComponent;flags.Tracking.recoChain=[TrackingComponent.AthenaChain]";;
  legacy_full) PRE="from TrkConfig.TrkConfigFlags import TrackingComponent;flags.Tracking.recoChain=[TrackingComponent.AthenaChain];flags.Tracking.doITkFastTracking=False";;
  acts) PRE="$SEEDS";;
  tcs) PRE="$SEEDS;$TCS";;
  tcs_px1) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.minPixel=[1]";;
  tcs_h2) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.maxHoles=[2]";;
  tcs_leg) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.minPixel=[1];flags.Tracking.ITkActsPass.maxHoles=[2]";;
  tcs_leg_sh) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.minPixel=[1];flags.Tracking.ITkActsPass.maxHoles=[2]"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_noskip) PRE="$SEEDS;$TCS;flags.Acts.skipDuplicateSeeds=False";;
  tcs_noskip_sh) PRE="$SEEDS;$TCS;flags.Acts.skipDuplicateSeeds=False"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_nofos) PRE="$SEEDS;$TCS;flags.Acts.forceTrackOnSeed=False";;
  tcs_nofos_sh) PRE="$SEEDS;$TCS;flags.Acts.forceTrackOnSeed=False"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_loose) PRE="$SEEDS;$TCS;$LOOSE";;
  tcs_loose_sh) PRE="$SEEDS;$TCS;$LOOSE"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_holes_sh) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.maxHoles=[3]"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_outl_sh) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.maxOutliers=[3]"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_ncl_sh) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.minClusters=[7]"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_px0_sh) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.minPixel=[0]"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_obs) PRE="$SEEDS;$TCS"; POST="from AthenaConfiguration.ComponentFactory import CompFactory;cfg.getEventAlgo('ActsTrackFindingAlg').TrackObserverTool=CompFactory.ActsTrk.TruthTrackObserverTool(FileName='ckftruth.txt')";;
  tcs_infl100) PRE="$SEEDS;$TCS"; POST="$(ckf inflateCovarianceTwoWay=True);$(ckf twoWayinflateCovarianceFactor=100.);$(ckf twoWaySmoothing=False)";;
  tcs_infl10) PRE="$SEEDS;$TCS"; POST="$(ckf inflateCovarianceTwoWay=True);$(ckf twoWayinflateCovarianceFactor=10.);$(ckf twoWaySmoothing=False)";;
  tcs_b2) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[2])";;
  tcs_b3) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[3])";;
  tcs_sh) PRE="$SEEDS;$TCS"; POST="$(ckf MaximumSharedHits=10)";;
  tcs_nostrip) PRE="$SEEDS;$TCS;flags.Tracking.ITkActsPass.useITkStripSeeding=False";;
  tcs_b2_sh) PRE="$SEEDS;$TCS"; POST="$(ckf numMeasurementsCutOff=[2]);$(ckf MaximumSharedHits=10)";;
  *) return 1;; esac; }
source ~/scripts/athena/acts-athena-ci/common/run.sh "$@"
