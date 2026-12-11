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
# CKF modifiers as suffixes on any variant: _nofos stay-on-seed off, _b2 branching, _sh shared hits <= 10
variant() { local v=$1 X="" Y=""
  case $v in *_sh) v=${v%_sh}; Y="$(ckf MaximumSharedHits=10)";; esac
  case $v in *_b2) v=${v%_b2}; Y="$(ckf numMeasurementsCutOff=[2]);$Y";; esac
  case $v in *_nofos) v=${v%_nofos}; X=";flags.Acts.forceTrackOnSeed=False";; esac
  base_variant $v || return 1; PRE="$PRE$X"; [ -n "$Y" ] && POST="$POST;${Y%;}"; return 0; }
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
