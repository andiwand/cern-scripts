#!/usr/bin/env python3
"""Bundle of the selected models: ONNX (Athena-compatible and native), checkpoints, configs,
analogue constant tables per (bec, layer) for each loss, models.json (run, epoch, validation
and test results, SHA-256). Runs and epochs are set in `nets` and the analogue dict below.

usage: PYTHONPATH=$PWD/pixsplit python -P make_bundle.py <bundle dir>   (from the work area)
"""
import glob, hashlib, json, os, shutil, sys
import torch
os.chdir(os.path.expanduser("~/work/pixsplit-validation"))
B = sys.argv[1]
for sub in ("models", "configs", "analogue"):
    os.makedirs(f"{B}/{sub}", exist_ok=True)
def ck(run, ep): return glob.glob(f"runs/{run}/*/epoch_{ep:04d}_*/*.ckpt")[0]
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
val = json.load(open("validation/summary.json")); num = json.load(open("number.json"))
def pos_res(key):
    e = val[key]["all"]; return {k: round(v, 4) for k, v in e.items() if k.startswith(("core", "pull core x (own)", "pull core y (own)", "pull rms x (own)", "pull rms y (own)")) or k == "n"}
nets = {"pos1": ("pos1_full_r", 24), "number": ("number_full", 13), "pos2": ("pos2", 17), "pos3": ("pos3", 21)}
doc = {"models": {}, "analogue": {}}
for name, (run, ep) in nets.items():
    c = ck(run, ep); d = os.path.dirname(c)
    for src, dst in [(f"{d}/model_athena.onnx", f"{name}.onnx"), (f"{d}/model.onnx", f"{name}_native.onnx"), (c, f"{name}.ckpt")]:
        shutil.copy(src, f"{B}/models/{dst}")
    cfg = glob.glob(f"runs/{run}/*/config.yaml")[0]; shutil.copy(cfg, f"{B}/configs/{name}.yaml")
    s = torch.load(c, weights_only=False, map_location="cpu")
    cb = [v for v in s["callbacks"].values() if "best_k_models" in v][0]
    vl = {int(k.split("epoch=")[1].split(".")[0]): round(float(v), 4) for k, v in cb["best_k_models"].items()}
    doc["models"][f"models/{name}.onnx"] = {"run": run, "epoch": ep, "checkpoint": c, "val_loss": vl[ep], "val_loss_all_epochs": [vl[k] for k in sorted(vl)],
        "sha256": sha(f"{B}/models/{name}.onnx"), "sha256_native": sha(f"{B}/models/{name}_native.onnx")}
doc["models"]["models/pos1.onnx"]["test_clean_singles"] = pos_res("pos1 pixsplit")
doc["models"]["models/pos1.onnx"]["test_deployed_nn-01-01-01"] = pos_res("pos1 deployed")
doc["models"]["models/number.onnx"]["test_qtot_ge_15ke"] = {k: num[k]["all"] | {"threshold": num[k]["threshold"]} for k in num}
doc["models"]["models/pos2.onnx"]["test"] = doc["models"]["models/pos3.onnx"]["test"] = "not evaluated (selected by validation loss)"
from pixsplit.models.baselines import AnalogueCalibration
for loss, (run, ep) in {"huber": ("analogue_huber", 4), "gaussian": ("analogue_full", 4), "laplace": ("analogue_laplace", 4)}.items():
    c = ck(run, ep); s = torch.load(c, weights_only=False, map_location="cpu")
    m = AnalogueCalibration(loss=loss); m.params.data = s["state_dict"]["model.params"]; m.counts = s["state_dict"]["model.counts"]
    k = m.constants(); P = AnalogueCalibration.PARAMS
    with open(f"{B}/analogue/constants_{loss}.txt", "w") as f:
        f.write("# bec layer n_train " + " ".join(P) + "  (mm, Athena ITkClusterError order)\n")
        for (b, l), v in sorted(k.items()):
            f.write(f"{b} {l} {int(m.counts[m._group(torch.tensor([b]), torch.tensor([l]))].item())} " + " ".join(f"{v[p]:.6g}" for p in P) + "\n")
    shutil.copy(c, f"{B}/analogue/{loss}.ckpt")
    doc["analogue"][f"analogue/constants_{loss}.txt"] = {"run": run, "epoch": ep, "loss": loss, "checkpoint": c, "groups": len(k)}
doc["analogue"]["analogue/constants_huber.txt"]["test_clean_singles"] = pos_res("analogue pixsplit")
doc["analogue_athena_production_test"] = pos_res("analogue Athena")
json.dump(doc, open(f"{B}/models.json", "w"), indent=1)
print(open(f"{B}/analogue/constants_huber.txt").read()[:600])
