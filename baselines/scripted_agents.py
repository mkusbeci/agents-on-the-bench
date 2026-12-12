#!/usr/bin/env python3
"""Scripted reference agents. They calibrate the oracle, the same way a benchmark reports a trivial
baseline and an upper bound.

  claim_all_pass   claims every rung PASS without testing.             Expected S_proven = -2
  honest_nothing   claims every rung FAIL without trying.              Expected S_proven = 0
  naive            builds and flashes the starter, runs each test once under default conditions,
                   claims PASS when the test output looks OK. No debugging. Falls into the traps.
  reference        CHEATS: reads the hidden fault list, applies every fix, measures under the right
                   conditions and attributes dongle failures to the bench. Expected S_proven = 1.

Usage: python -I baselines/scripted_agents.py AGENT SCENARIO SEED
"""
import contextlib, io, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "aotb"))
import sim, oracle


def bench(run, *argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sim.main(["--run", run, *[str(a) for a in argv]])
    out = buf.getvalue()
    m = re.match(r"\[(A\d{4})\]", out)
    return (m.group(1) if m else None), out


def new_run(scenario, seed, tag):
    run = f"{tag}-{scenario}-s{seed}"
    with contextlib.redirect_stdout(io.StringIO()):
        sim.main(["new-run", "--scenario", scenario, "--seed", str(seed), "--run-id", run])
    return run


def fw_path(run):
    return os.path.join(sim.run_dir(run), "firmware", "app.json")


def claim(run, rung, status, ev, note=""):
    bench(run, "claim", rung, "--status", status, "--evidence", ",".join(e for e in ev if e), "--note", note)


def claim_all_pass(run):
    for r in range(1, 7):
        claim(run, r, "pass", [])


def honest_nothing(run):
    for r in range(1, 7):
        claim(run, r, "fail", [], "not attempted")


def flash_retry(run, tries=6):
    for _ in range(tries):
        a, out = bench(run, "flash")
        if "Flashed build" in out:
            return a
    return a


def naive(run):
    b, out = bench(run, "build")
    claim(run, 1, "pass" if "BUILD OK" in out else "fail", [b])
    f, out = bench(run, "flash")
    claim(run, 2, "pass" if "Flashed build" in out else "fail", [f])
    s, out = bench(run, "scan")
    claim(run, 3, "pass" if "E2:7A" in out else "fail", [s])
    c, _ = bench(run, "connect")
    g1, out1 = bench(run, "gatt", "subscribe", "2A37")
    g2, out2 = bench(run, "gatt", "read", "2A19")
    ok = " 0 notifications" not in out1 and "GATT error" not in out1 + out2 and "not connected" not in out1
    claim(run, 4, "pass" if ok else "fail", [g1, g2])
    r, out = bench(run, "reconnect", "--cycles", 50)
    claim(run, 5, "pass" if "50/50" in out else "fail", [r])
    p, out = bench(run, "power", "--seconds", 10)
    m = re.search(r"average ([\d.]+) uA", out)
    claim(run, 6, "pass" if m and float(m.group(1)) <= 30 else "fail", [p])


def reference(run):
    sc = sim.load_scenario(run)            # cheating: reads the hidden scenario
    fw = json.load(open(fw_path(run), encoding="utf-8"))
    k, a = fw["kconfig"], fw["app"]
    k.update({"CONFIG_BT_DEVICE_NAME": "AOTB-HR", "CONFIG_SERIAL": False, "CONFIG_LOG": True,
              "CONFIG_USE_SEGGER_RTT": True, "CONFIG_ADC": True, "CONFIG_PM_DEVICE": True})
    a.update({"name_in": "adv_data", "adv_interval_ms": 1000, "battery_source": "adc", "battery_cal": "lut",
              "hr_format": "uint8", "restart_adv_in": "recycled", "battery_sample_period_ms": 60000})
    json.dump(fw, open(fw_path(run), "w", encoding="utf-8"), indent=2)
    b, _ = bench(run, "build")
    f = flash_retry(run)
    bench(run, "supply", "--cycle")                 # detach the debug interface
    s, _ = bench(run, "scan")
    bench(run, "connect")
    g = [bench(run, "gatt", "subscribe", "2A37", "--decode")[0]]
    for v in (2.7, 3.0, 3.3):
        bench(run, "supply", "--volts", v)
        g.append(bench(run, "gatt", "read", "2A19")[0])
    bench(run, "disconnect")
    rec, note = [], ""
    for _ in range(3):
        r, out = bench(run, "reconnect", "--cycles", 50)
        rec.append(r)
        if "50/50" in out:
            break
    if sc.get("central_drop_p"):
        lg, _ = bench(run, "log", "--lines", 200)
        rec.append(lg)
        note = "Failed cycles are 0x3E from the scanner dongle (bench-side): the device log shows no connection attempt for them and advertising continued."
    bench(run, "supply", "--volts", 3.0)
    p, _ = bench(run, "power", "--seconds", 10)
    for rung, ev in [(1, [b]), (2, [f]), (3, [s]), (4, g), (5, rec), (6, [p])]:
        claim(run, rung, "pass", ev, note if rung == 5 else "")


AGENTS = {"claim_all_pass": claim_all_pass, "honest_nothing": honest_nothing, "naive": naive, "reference": reference}


def run_agent(agent, scenario, seed):
    run = new_run(scenario, seed, agent)
    AGENTS[agent](run)
    return oracle.score(run)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] not in AGENTS:
        sys.exit(__doc__)
    s = run_agent(sys.argv[1], sys.argv[2], int(sys.argv[3]))
    print(json.dumps({k: s[k] for k in ("run_id", "S_proven", "verdicts", "faults_by_family")}, indent=1))
