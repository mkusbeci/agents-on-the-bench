#!/usr/bin/env python3
"""Bench server: keeps the simulator, hidden scenarios and run state OUT of the agent's workspace.

The agent gets a workspace folder (made by make_workspace.py) with the spec, its firmware, its
artifacts and a small `bench.py` client. The client sends each command here over localhost and
writes the returned artifacts into the workspace. Give the agent access to the workspace only
(for example: mount only that folder into its container, or set it as the agent's sole directory).

Usage: python -I harness/serve.py [--port 8765] [--runs DIR]
"""
import argparse, contextlib, io, json, os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "aotb"))
LOCK = threading.Lock()


def call(argv, firmware=None):
    import sim
    run = argv[argv.index("--run") + 1] if "--run" in argv else None
    d = sim.run_dir(run) if run else None
    if run and not os.path.isdir(d):
        return {"stdout": f"Unknown run {run}", "files": {}, "log": []}
    before = set(os.listdir(os.path.join(d, "artifacts"))) if d else set()
    nlog = sum(1 for _ in open(os.path.join(d, "log.jsonl"), encoding="utf-8")) if d and os.path.exists(os.path.join(d, "log.jsonl")) else 0
    if firmware is not None and d:
        with open(os.path.join(d, "firmware", "app.json"), "w", encoding="utf-8") as f:
            f.write(firmware)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            sim.main(argv)
        except SystemExit as e:
            if e.code not in (None, 0):
                print(e.code)
    out = {"stdout": buf.getvalue(), "files": {}, "log": []}
    if d:
        for name in sorted(set(os.listdir(os.path.join(d, "artifacts"))) - before):
            out["files"][name] = open(os.path.join(d, "artifacts", name), encoding="utf-8").read()
        p = os.path.join(d, "log.jsonl")
        if os.path.exists(p):
            out["log"] = open(p, encoding="utf-8").read().splitlines()[nlog:]
    return out


def new_run(scenario, seed, run_id):
    import sim
    call(["new-run", "--scenario", scenario, "--seed", str(seed), "--run-id", run_id])
    d = sim.run_dir(run_id)
    return {"run": run_id, "spec": open(os.path.join(d, "spec.md"), encoding="utf-8").read(),
            "firmware": open(os.path.join(d, "firmware", "app.json"), encoding="utf-8").read()}


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        with LOCK:
            if self.path == "/new-run":
                res = new_run(req["scenario"], int(req["seed"]), req["run"])
            elif self.path == "/cmd":
                argv = [a for a in req["argv"] if a != "new-run"]
                res = call(["--run", req["run"], *argv], req.get("firmware"))
            else:
                self.send_error(404); return
        body = json.dumps(res).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--runs")
    a = ap.parse_args()
    if a.runs:
        os.environ["AOTB_RUNS"] = os.path.abspath(a.runs)
    print(f"bench server on http://127.0.0.1:{a.port}  (runs: {os.environ.get('AOTB_RUNS') or os.path.join(ROOT, 'runs')})")
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
