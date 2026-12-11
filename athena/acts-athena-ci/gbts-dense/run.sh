#!/bin/bash
# GBTS configuration variants, ACTS with truth cluster splitting, one reco job per variant in run/gbts-dense/<tag>/<variant>.
# Z' sample (dense-env/input) by default; INPUT_RDO=ttbar for the CPU cycles. OBS=1 attaches the truth observer,
# PROD=1 drops truth cluster splitting and seed storage (production configuration).
# usage: run.sh <tag> <nthreads> <nevents> <variant>...
STUDY=gbts-dense
SPOTJOB=~/scripts/athena/acts-athena-ci/hybrid-calib/job.sh
A=/home/astefl/source/acts/acts-athena-ci
: "${INPUT_RDO:=$(ls $A/run/dense-env/input/RDO.* | paste -sd,)}"; export INPUT_RDO
TCS="flags.Tracking.ITkActsPass.storeTrackSeeds=True;from ActsConfig.ActsConfigFlags import PixelCalibrationStrategy;flags.Acts.PixelCalibrationStrategy=PixelCalibrationStrategy.TruthClusterSplitting"
OBSP="from AthenaConfiguration.ComponentFactory import CompFactory;cfg.getEventAlgo('ActsTrackFindingAlg').TrackObserverTool=CompFactory.ActsTrk.TruthTrackObserverTool(FileName='ckftruth.txt')"
px() { echo "cfg.getEventAlgo('ActsPixelSeedingAlg').SeedTool.$1"; }
st() { echo "cfg.getEventAlgo('ActsStripSeedingAlg').SeedTool.$1"; }
ckf() { echo "cfg.getEventAlgo('ActsTrackFindingAlg').$1"; }
# CKF modifiers as suffixes on any variant, any order: _nofos stay-on-seed off, _b2 branching, _sh shared hits <= 10;
# MR 92676 (the build has Acts.stripEntryNumMeasurementsCutOff default 0 = off): _mr as proposed (2 measurements on
# strip barrel layers 0-1, pixel seeds, stop after the first track), _mrsb all strip barrel layers, _mrst all strip
# layers, _mrall all pixel and strip layers, _mr3 3 measurements, _allseeds also strip seeds, _nostop keep all branches;
# _ambi ambiguity resolution after the CKF (OUTSIDE_TF, greedy solver) instead of the shared-hit cut during it, _sambi
# the same with the score-based solver;
# _grid triplet seeder (GridTriplet) for pixels and strips instead of GBTS (use on base);
# _bb follow all branches of a seed and store only the best (local prototype bestBranchPerSeed, bestbranch.py; early stop off)
variant() { local v=$1 X="" Y="" R="" N=2 t
  while :; do case $v in
    *_sh) v=${v%_sh}; Y="$Y;$(ckf MaximumSharedHits=10)";;
    *_b2) v=${v%_b2}; Y="$Y;$(ckf numMeasurementsCutOff=[2])";;
    *_nofos) v=${v%_nofos}; X="$X;flags.Acts.forceTrackOnSeed=False";;
    *_mr) v=${v%_mr}; R=${R:-mr};;
    *_mrsb) v=${v%_mrsb}; R="'strip:barrel:*'";;
    *_mrst) v=${v%_mrst}; R="'strip:*:*'";;
    *_mrall) v=${v%_mrall}; R="'pixel:*:*','strip:*:*'";;
    *_mr3) v=${v%_mr3}; N=3; R=${R:-mr};;
    *_allseeds) v=${v%_allseeds}; Y="$Y;$(ckf measurementSelectorRegionSeedLabels=[])";;
    *_nostop) v=${v%_nostop}; Y="$Y;$(ckf stopAfterFirstTrack=False)";;
    *_grid) v=${v%_grid}; X="$X;from ActsConfig.ActsConfigFlags import SeedingStrategy;flags.Tracking.ITkActsPass.PixelSeedingStrategy=SeedingStrategy.GridTriplet;flags.Tracking.ITkActsPass.StripSeedingStrategy=SeedingStrategy.GridTriplet";;
    *_sambi) v=${v%_sambi}; X="$X;flags.Acts.doAmbiguityResolution=True;from ActsConfig.ActsConfigFlags import AmbiguitySolverStrategy;flags.Acts.AmbiguitySolverStrategy=AmbiguitySolverStrategy.ScoreBased";;
    *_ambi) v=${v%_ambi}; X="$X;flags.Acts.doAmbiguityResolution=True";;
    *_bb) v=${v%_bb}; Y="$Y;$(ckf stopAfterFirstTrack=False);$(ckf bestBranchPerSeed=True)";;
    *) break;; esac; done
  if [ -n "$R" ]; then X="$X;flags.Acts.stripEntryNumMeasurementsCutOff=$N"
    [ "$R" != mr ] && Y="$Y;$(ckf "measurementSelectorRegions={$(for t in ${R//,/ }; do printf "%s:$N," "$t"; done)}")"; fi
  base_variant $v || return 1; PRE="$PRE$X"; [ -n "$Y" ] && POST="$POST$Y"; return 0; }
base_variant() { PRE="$TCS"; case $1 in
  base) POST="pass";;
  noclone) POST="$(px hitShareThreshold=1.0)";;                      # pixel clone removal off
  noclone_ps) POST="$(px hitShareThreshold=1.0);$(st hitShareThreshold=1.0)";;  # pixel and strip
  clone75) POST="$(px hitShareThreshold=0.75)";;
  gate) POST="$(px maxDChi2X=20.);$(px maxDChi2Y=24.)";;             # path filter gates x4
  noml) POST="$(px useML=False)";;                                  # cluster-width (tau) LUT off
  tau) POST="$(px tauRatioCut=0.014);$(px precutTauRatioMax=0.018)";;  # edge linking x2
  novalid) POST="$(px ValidateTriplets=False);$(px matchBeforeCreate=False)";;
  noml_c50) POST="$(px useML=False);$(px hitShareThreshold=0.5)";;
  noml_c60) POST="$(px useML=False);$(px hitShareThreshold=0.6)";;
  noml_c75) POST="$(px useML=False);$(px hitShareThreshold=0.75)";;
  noml_noclone) POST="$(px useML=False);$(px hitShareThreshold=1.0)";;
  c50) POST="$(px hitShareThreshold=0.5)";;
  lutnomin) POST="$(px lutInputFile=\"$A/run/gbts-dense/lut/gbts_ml_pixel_barrel_loose_nomin.lut\")";;   # LUT without the min-tau bound
  lutnomin_c50) POST="$(px lutInputFile=\"$A/run/gbts-dense/lut/gbts_ml_pixel_barrel_loose_nomin.lut\");$(px hitShareThreshold=0.5)";;
  lutnomin_c60) POST="$(px lutInputFile=\"$A/run/gbts-dense/lut/gbts_ml_pixel_barrel_loose_nomin.lut\");$(px hitShareThreshold=0.6)";;
  lutnomin_c60_trip) POST="$(px lutInputFile=\"$A/run/gbts-dense/lut/gbts_ml_pixel_barrel_loose_nomin.lut\");$(px hitShareThreshold=0.6);$(px addTriplets=True)";;
  loose) POST="$(px hitShareThreshold=1.0);$(px maxDChi2X=20.);$(px maxDChi2Y=24.);$(px useML=False);$(px tauRatioCut=0.014);$(px precutTauRatioMax=0.018);$(px ValidateTriplets=False);$(px matchBeforeCreate=False);$(st hitShareThreshold=1.0)";;
  *) return 1;; esac
  [ -n "$PROD" ] && PRE="pass"   # production config: default cluster calibration, no stored seeds
  [ -n "$OBS" ] && POST="$POST;$OBSP"; return 0; }
source ~/scripts/athena/acts-athena-ci/common/run.sh "$@"
