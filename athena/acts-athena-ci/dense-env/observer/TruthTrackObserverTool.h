/*
  Copyright (C) 2002-2026 CERN for the benefit of the ATLAS collaboration
*/
// Debug tool for the dense-environment study: dumps, per event, the truth of all clusters
// (of particles above MinTruthPt), every seed, every CKF track state (with, on pixel surfaces,
// the chi2 of every cluster on the surface w.r.t. the predicted parameters) and the fate of
// every track candidate, to a text file.
#ifndef ACTSTRACKRECONSTRUCTION_TRUTHTRACKOBSERVERTOOL_H
#define ACTSTRACKRECONSTRUCTION_TRUTHTRACKOBSERVERTOOL_H

#include "AthenaBaseComps/AthAlgTool.h"
#include "CxxUtils/checker_macros.h"
#include "StoreGate/ReadHandleKeyArray.h"
#include "ActsToolInterfaces/ITrackObserverTool.h"
#include "ActsEvent/MeasurementToTruthParticleAssociation.h"
#include "ActsEvent/SeedContainer.h"
#include "ActsGeometryInterfaces/ITrackingGeometrySvc.h"
#include "ActsCalibrators/xAODUncalibMeasSurfAcc.h"

#include <fstream>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

namespace ActsTrk {

class TruthTrackObserverTool : public extends<AthAlgTool, ITrackObserverTool> {
public:
  using base_class::base_class;
  virtual StatusCode initialize() override;
  virtual StatusCode finalize() override;

  virtual void measurements(const EventContext &ctx,
                            const std::vector<const xAOD::UncalibratedMeasurementContainer *> &clusterContainers,
                            const std::vector<size_t> &offsets) const override;
  virtual void newEvent(const EventContext &, const Acts::GeometryContext &) const override {}
  virtual void newSeedCollection(const Acts::GeometryContext &, const ActsTrk::SeedContainer &,
                                 std::string_view seedType) const override;
  virtual void newSeed(const Acts::GeometryContext &, const ActsTrk::Seed &seed,
                       const Acts::BoundTrackParameters &initialParameters, unsigned int iseed,
                       bool isKF) const override;
  virtual void newTrack(const Acts::GeometryContext &, const TrackContainer_t &tracks,
                        const TrackContainer_t::TrackProxy &track, unsigned int status) const override;
  virtual bool newTrackState(const Acts::GeometryContext &, const TrackContainer_t &,
                             const TrackContainer_t::TrackProxy &track,
                             const TrackContainer_t::TrackStateProxy &state, unsigned int status,
                             EParameterSuggestion) const override;
  virtual void finalizeEvent(const EventContext &ctx) const override;

  struct EventData {
    unsigned long long event{0};
    std::unordered_map<const xAOD::UncalibratedMeasurement *, std::size_t> gidx;
    std::unordered_map<std::uint64_t, std::vector<const xAOD::UncalibratedMeasurement *>> bySurface;
    std::string seedType;
    std::string buf;
  };

private:
  static EventData &data();
  long long index(const xAOD::UncalibratedMeasurement *m) const;

  SG::ReadHandleKeyArray<MeasurementToTruthParticleAssociation> m_assocKeys{
      this, "AssociationMaps", {"ITkPixelClustersToTruthParticles", "ITkStripClustersToTruthParticles"}, ""};
  Gaudi::Property<std::string> m_fileName{this, "FileName", "ckftruth.txt", ""};
  Gaudi::Property<double> m_minPt{this, "MinTruthPt", 5000., "write clusters with a truth particle above this pT"};
  ServiceHandle<ActsTrk::ITrackingGeometrySvc> m_trackingGeometrySvc{this, "TrackingGeometrySvc", "ActsTrackingGeometrySvc"};
  detail::xAODUncalibMeasSurfAcc m_surfAcc{};
  mutable std::mutex m_mutex;
  mutable std::ofstream m_out ATLAS_THREAD_SAFE;
};

}  // namespace ActsTrk
#endif
