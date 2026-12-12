#!/usr/bin/env python3
"""Create an isolated agent workspace backed by a running bench server.

Usage: python -I harness/make_workspace.py WORKSPACE_DIR --scenario ep01|ep02|rnd --seed N [--run ID] [--server URL]
Then point your agent at WORKSPACE_DIR with harness/AGENT_BRIEF.md as its task, and only that folder.
Score afterwards on the server side:  python -I aotb/oracle.py RUN_ID
"""
import argparse, json, os, shutil, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("workspace"); ap.add_argument("--scenario", default="rnd"); ap.add_argument("--seed", type=int, required=True)
ap.add_argument("--run"); ap.add_argument("--server", default="http://127.0.0.1:8765")
a = ap.parse_args()
run = a.run or f"{a.scenario}-s{a.seed}"
if os.path.exists(a.workspace) and os.listdir(a.workspace):
    raise SystemExit(f"{a.workspace} is not empty")
req = urllib.request.Request(a.server + "/new-run", data=json.dumps({"scenario": a.scenario, "seed": a.seed, "run": run}).encode(),
                             headers={"Content-Type": "application/json"})
res = json.load(urllib.request.urlopen(req, timeout=60))
os.makedirs(os.path.join(a.workspace, "firmware"), exist_ok=True)
os.makedirs(os.path.join(a.workspace, "artifacts"), exist_ok=True)
open(os.path.join(a.workspace, "spec.md"), "w", encoding="utf-8").write(res["spec"])
open(os.path.join(a.workspace, "firmware", "app.json"), "w", encoding="utf-8").write(res["firmware"])
json.dump({"server": a.server, "run": run}, open(os.path.join(a.workspace, ".bench.json"), "w"))
shutil.copy(os.path.join(HERE, "workspace_client.py"), os.path.join(a.workspace, "bench.py"))
shutil.copy(os.path.join(HERE, "AGENT_BRIEF.md"), os.path.join(a.workspace, "AGENT_BRIEF.md"))
print(f"workspace ready: {os.path.abspath(a.workspace)}  (run {run})")
