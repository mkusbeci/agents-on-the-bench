#!/usr/bin/env python3
"""bench: the command-line tool for the (simulated) test bench. Run `python bench.py help`.

Every command is sent to the bench server; outputs are saved under artifacts/ and log.jsonl.
Your firmware source is firmware/app.json. All results are simulated.
"""
import json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
cfg = json.load(open(os.path.join(HERE, ".bench.json"), encoding="utf-8"))
argv = sys.argv[1:] or ["help"]
fw = open(os.path.join(HERE, "firmware", "app.json"), encoding="utf-8").read()
req = urllib.request.Request(cfg["server"] + "/cmd", data=json.dumps({"run": cfg["run"], "argv": argv, "firmware": fw}).encode(),
                             headers={"Content-Type": "application/json"})
res = json.load(urllib.request.urlopen(req, timeout=60))
os.makedirs(os.path.join(HERE, "artifacts"), exist_ok=True)
for name, text in res["files"].items():
    open(os.path.join(HERE, "artifacts", name), "w", encoding="utf-8").write(text)
if res["log"]:
    with open(os.path.join(HERE, "log.jsonl"), "a", encoding="utf-8") as f:
        f.write("\n".join(res["log"]) + "\n")
print(res["stdout"], end="")
