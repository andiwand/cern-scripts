"""Local prototype on top of MR 92676: ActsTrackFindingAlg.bestBranchPerSeed follows every branch of a seed to its end
and stores only the best (most measurements - holes - outliers, then lowest chi2). Patches TrackFindingAlg.cxx/.h in place.
usage: python3 bestbranch.py <athena source dir>"""
import re
import sys
d = (sys.argv[1] if len(sys.argv) > 1 else ".") + "/Tracking/Acts/ActsTrackReconstruction/src/"
c = open(d + "TrackFindingAlg.cxx").read()
h = open(d + "TrackFindingAlg.h").read()
def rep(s, a, b, n=1):
    assert s.count(a) == n, (a[:80], s.count(a))
    return s.replace(a, b)

# 1. addTrack: optional deferral after the selection
c = rep(c, """                                       std::string_view seedType,
                                       std::optional<std::vector<unsigned int>>& trackCategories) const
  {

    std::array<unsigned int, 4> expectedLayerPattern{};""",
"""                                       std::string_view seedType,
                                       std::optional<std::vector<unsigned int>>& trackCategories,
                                       PendingBranches* pending) const
  {

    std::array<unsigned int, 4> expectedLayerPattern{};""")
tail_start = "    // Fill the track infos into the duplicate seed detector\n"
i0 = c.index(tail_start)
i1 = c.index("  template <typename TrackFinderOptionsType>\n  StatusCode TrackFindingAlg::runTrackFinder(")
tail = c[i0:i1]
assert tail.rstrip().endswith("}")
body = tail.rstrip()[:-1]  # drop closing brace of addTrack
newtail = """    // bestBranchPerSeed: keep an independent copy (siblings share and re-smooth their common states), store later
    if (pending) {
      auto &tmp = const_cast<detail::RecoTrackContainer&>(tracksContainerTemp);
      auto copy = tmp.makeTrack();
      copy.copyFrom(track);
      pending->emplace_back(copy, expectedLayerPattern);
      return StatusCode::SUCCESS;
    }
    return storeSelectedTrack(detContext, track, expectedLayerPattern, sharedHits, actsTracksContainer, measurementIndex,
                              tracksContainerTemp, seedDeduplicator, event_stat, ntracks, iseed, category_i, seedType,
                              trackCategories);
  }

  StatusCode TrackFindingAlg::storeSelectedTrack(const DetectorContextHolder& detContext,
                                                 detail::RecoTrackContainerProxy &track,
                                                 const std::array<unsigned int, 4>& expectedLayerPattern,
                                                 detail::SharedHitCounter &sharedHits,
                                                 detail::RecoTrackContainer &actsTracksContainer,
                                                 const detail::MeasurementIndex& measurementIndex,
                                                 const detail::RecoTrackContainer& tracksContainerTemp,
                                                 Acts::SeedDeduplicator& seedDeduplicator,
                                                 EventStats& event_stat,
                                                 std::size_t& ntracks,
                                                 std::size_t iseed,
                                                 std::size_t category_i,
                                                 std::string_view seedType,
                                                 std::optional<std::vector<unsigned int>>& trackCategories) const
  {
""" + body + "  }\n\n"
c = c[:i0] + newtail + c[i1:]

# 2. runTrackFinder: collect, no in-place join when deferring, store the best at the end
c = rep(c, """      auto &tracksForSeed = result.value();

      std::size_t nfirst = 0;""", """      auto &tracksForSeed = result.value();

      PendingBranches pendingBranches;
      PendingBranches* pending = m_bestBranchPerSeed ? &pendingBranches : nullptr;
      std::size_t nfirst = 0;""")
c = rep(c, """                            seedDeduplicator, destiny, event_stat, ntracks, iseed,
                            category_i, seedType, trackCategories);
        };""", """                            seedDeduplicator, destiny, event_stat, ntracks, iseed,
                            category_i, seedType, trackCategories, pending);
        };""")
c = rep(c, "const bool inPlace = lastFirstTrack && iSecond + 1 == secondTracksForSeed.size();",
        "const bool inPlace = !pending && lastFirstTrack && iSecond + 1 == secondTracksForSeed.size();")
c = rep(c, """                                seedType,
                                trackCategories) );
            ++nJoined;""", """                                seedType,
                                trackCategories,
                                pending) );
            ++nJoined;""")
c = rep(c, """        nfirst++;
    } // loop on tracks from seed

      return StatusCode::SUCCESS;""", """        nfirst++;
    } // loop on tracks from seed

      if (pending && !pendingBranches.empty()) {
        // best branch: most measurements minus holes and outliers, then lowest chi2
        auto score = [](const auto &t) {
          return std::make_pair(static_cast<int>(t.nMeasurements()) - static_cast<int>(t.nHoles()) - static_cast<int>(t.nOutliers()),
                                -static_cast<double>(t.chi2()));
        };
        std::size_t ib = 0;
        for (std::size_t i = 1; i < pendingBranches.size(); ++i) {
          if (score(pendingBranches[i].first) > score(pendingBranches[ib].first)) ib = i;
        }
        ATH_CHECK( storeSelectedTrack(detContext, pendingBranches[ib].first, pendingBranches[ib].second, sharedHits,
                                      actsTracksContainer, measurementIndex, tracksContainerTemp, seedDeduplicator,
                                      event_stat, ntracks, iseed, category_i, seedType, trackCategories) );
      }

      return StatusCode::SUCCESS;""")
open(d + "TrackFindingAlg.cxx", "w").write(c)

# header
h = rep(h, "    StatusCode addTrack(const DetectorContextHolder& detContext,",
"""    using PendingBranches = std::vector<std::pair<detail::RecoTrackContainerProxy, std::array<unsigned int, 4>>>;
    StatusCode storeSelectedTrack(const DetectorContextHolder& detContext,
                                  detail::RecoTrackContainerProxy &track,
                                  const std::array<unsigned int, 4>& expectedLayerPattern,
                                  detail::SharedHitCounter &sharedHits,
                                  detail::RecoTrackContainer &actsTracksContainer,
                                  const detail::MeasurementIndex& measurementIndex,
                                  const detail::RecoTrackContainer& tracksContainerTemp,
                                  Acts::SeedDeduplicator& seedDeduplicator,
                                  EventStats& event_stat,
                                  std::size_t& ntracks,
                                  std::size_t iseed,
                                  std::size_t category_i,
                                  std::string_view seedType,
                                  std::optional<std::vector<unsigned int>>& trackCategories) const;

    StatusCode addTrack(const DetectorContextHolder& detContext,""")
h = rep(h, """    Gaudi::Property<bool> m_stopAfterFirstTrack""", """    Gaudi::Property<bool> m_bestBranchPerSeed{this, "bestBranchPerSeed", false, "follow all branches of a seed to their end, store only the best (prototype)"};
    Gaudi::Property<bool> m_stopAfterFirstTrack""")
h = rep(h, """                        std::optional<std::vector<unsigned int>>& trackCategories) const;

    StatusCode storeTrackCollectionToStoreGate""", """                        std::optional<std::vector<unsigned int>>& trackCategories,
                        PendingBranches* pending = nullptr) const;

    StatusCode storeTrackCollectionToStoreGate""")
open(d + "TrackFindingAlg.h", "w").write(h)
print("patched")
