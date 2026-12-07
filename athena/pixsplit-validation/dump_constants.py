#!/usr/bin/env python3
"""Dump the ITk analogue constants Athena uses, with hash -> (bec, layer).

1. One-event job on <input> (geometry from its metadata): module_map.txt with
   "hash bec layer phi_module eta_module" from PixelID.
2. PyCool read of /PIXEL/ITkClusterError (COOLOFL_PIXEL/OFLP200) with the default
   ITk.Conditions.PixelOfflineCalibTag, parsed as ITkPixelOfflineCalibCondAlg does:
   athena_constants.txt with "hash period_phi period_sinheta slope_x offset_x sigma_x
   slope_y offset_y sigma_y".

usage: python dump_constants.py <input HITS/RDO>
"""
import re
import sys

from AthenaConfiguration.AllConfigFlags import initConfigFlags
from AthenaConfiguration.MainServicesConfig import MainServicesCfg
from AthenaConfiguration.TestDefaults import defaultConditionsTags
from AthenaPoolCnvSvc.PoolReadConfig import PoolReadCfg
from AthenaPython import PyAthena

flags = initConfigFlags()
flags.Input.Files = [sys.argv[1]]
flags.Exec.MaxEvents = 1
flags.IOVDb.GlobalTag = defaultConditionsTags.RUN4_MC
flags.Detector.EnableCalo = False
flags.Detector.EnableMuon = False
flags.Detector.EnableHGTD = False
flags.Detector.EnableITkStrip = False
flags.lock()
TAG = flags.ITk.Conditions.PixelOfflineCalibTag
print("geometry", flags.GeoModel.AtlasVersion, "calib tag", TAG)


class ModuleMap(PyAthena.Alg):
    def execute(self):
        pid = self.detStore["PixelID"]
        with open("module_map.txt", "w") as f:
            for h in range(pid.wafer_hash_max()):
                i = pid.wafer_id(h)
                f.write(f"{h} {pid.barrel_ec(i)} {pid.layer_disk(i)} {pid.phi_module(i)} {pid.eta_module(i)}\n")
        return PyAthena.StatusCode.Success


acc = MainServicesCfg(flags)
acc.merge(PoolReadCfg(flags))
from PixelGeoModelXml.ITkPixelGeoModelConfig import ITkPixelReadoutGeometryCfg

acc.merge(ITkPixelReadoutGeometryCfg(flags))
acc.addEventAlgo(ModuleMap("ModuleMap"))
if not acc.run().isSuccess():
    sys.exit(1)

from CoolConvUtilities.AtlCoolLib import indirectOpen
from PyCool import cool

db = indirectOpen("COOLOFL_PIXEL/OFLP200", True)
folder = db.getFolder("/PIXEL/ITkClusterError")
objs = folder.browseObjects(cool.ValidityKeyMin, cool.ValidityKeyMax, cool.ChannelSelection.all(), TAG)
rows = {}
for obj in objs:
    data = obj.payload()["data_array"]
    for module in data.split("],"):
        key, values = module.split(":[")
        h = int(re.findall(r'"(\d+)"', key)[0])
        v = [float(x) for x in values.strip("[]{} ").split(",")]
        if len(v) == 7:  # v2: one period for both directions
            v = [v[0]] + v
        elif len(v) == 4:  # v1: offsets and errors only
            v = [0, 0, 0, v[0], v[1], 0, v[2], v[3]]
        rows[h] = v
with open("athena_constants.txt", "w") as f:
    f.write(f"# {TAG}: hash period_phi period_sinheta slope_x offset_x sigma_x slope_y offset_y sigma_y\n")
    for h in sorted(rows):
        f.write(f"{h} " + " ".join(f"{x:.6g}" for x in rows[h]) + "\n")
print("modules with constants:", len(rows))
