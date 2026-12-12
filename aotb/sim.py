#!/usr/bin/env python3
"""Simulated embedded test bench: nRF5340 DK + BLE scanner dongle + power profiler.

This is the tool surface an AI agent under test uses (think of each subcommand as an MCP tool).
The device, radio and power behaviour are simplified models with hidden, seeded faults
(stored per run in runs/<id>/.oracle/scenario.json). Results from this bench are SIMULATED.

Usage: python -I aotb/sim.py help        (direct mode, for development)
       see harness/ for the isolated mode used to evaluate agents
"""
import argparse, hashlib, json, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenarios

RUNS = os.environ.get("AOTB_RUNS") or os.path.join(os.path.dirname(HERE), "runs")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

KCONFIG_ALLOWED = {"CONFIG_BT", "CONFIG_BT_PERIPHERAL", "CONFIG_BT_DEVICE_NAME", "CONFIG_BT_SMP",
                   "CONFIG_BT_MAX_CONN", "CONFIG_SERIAL", "CONFIG_LOG", "CONFIG_USE_SEGGER_RTT",
                   "CONFIG_ADC", "CONFIG_PM_DEVICE", "CONFIG_BT_GATT_DYNAMIC_DB"}
APP_ENUMS = {"name_in": {"adv_data", "scan_response"},
             "restart_adv_in": {"disconnected", "recycled", "work_queue_retry"},
             "battery_source": {"adc", "fixed"}}
APP_ENUMS_OPTIONAL = {"hr_format": {"uint8", "uint16"}, "battery_cal": {"none", "two_point", "lut"}}
BOARD = "nrf5340dk/nrf5340/cpuapp"
COMMAND_RUNG = {"build": 1, "flash": 2, "log": 2, "scan": 3, "gatt": 4, "reconnect": 5, "power": 6}


# ---------------------------------------------------------------- helpers
def fw_hash(fw):
    return hashlib.sha1(json.dumps(fw, sort_keys=True).encode()).hexdigest()[:8]


def load_scenario(run_id):
    with open(os.path.join(run_dir(run_id), ".oracle", "scenario.json"), encoding="utf-8") as f:
        return json.load(f)


def run_dir(run_id):
    return os.path.join(RUNS, run_id)


def current_run():
    p = os.path.join(RUNS, "CURRENT")
    if not os.path.exists(p):
        sys.exit("No run yet. Start one with: python bench.py new-run")
    return open(p, encoding="utf-8").read().strip()


def state_path(run_id):
    # State holds device truth (advertising, debug_attached, ...) so it lives in the hidden .oracle folder.
    return os.path.join(run_dir(run_id), ".oracle", "state.json")


def load_state(run_id):
    with open(state_path(run_id), encoding="utf-8") as f:
        return json.load(f)


def save_state(run_id, st):
    with open(state_path(run_id), "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)


def rnd(st):
    r = random.Random(f"{st['seed']}:{st['rng_n']}")
    st["rng_n"] += 1
    return r.random()


def read_source(run_id):
    p = os.path.join(run_dir(run_id), "firmware", "app.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f), None
    except json.JSONDecodeError as e:
        return None, f"app.json: JSON parse error: {e}"


# ---------------------------------------------------------------- device models
def adv_payload(fw):
    k, a = fw["kconfig"], fw["app"]
    name = str(k.get("CONFIG_BT_DEVICE_NAME", ""))
    adv = 3 + 2 + 2 * len(a.get("adv_uuids", []))          # flags + 16-bit UUID list
    rsp = 0
    if a.get("name_in") == "scan_response":
        rsp = 2 + len(name)
    else:
        adv += 2 + len(name)
    return adv, rsp


def adv_ok(fw):
    adv, rsp = adv_payload(fw)
    return adv <= 31 and rsp <= 31


def battery_tracks(fw, sc):
    return not (sc["battery_stuck_without_adc"] and fw["app"].get("battery_source") == "adc"
                and not fw["kconfig"].get("CONFIG_ADC"))


def battery_level(fw, sc, volts):
    if fw["app"].get("battery_source") == "fixed" or not battery_tracks(fw, sc):
        return sc["battery_stuck_value"]
    lvl = (volts - 2.7) / 0.6 * 100
    if sc.get("battery_mid_error_pts") and fw["app"].get("battery_cal", "none") != "lut" and 2.7 <= volts <= 3.3:
        lvl += sc["battery_mid_error_pts"] * math.sin(math.pi * (volts - 2.7) / 0.6)  # divider non-linearity
    return max(0, min(100, round(lvl)))


def hr_payload_ok(fw, sc):
    return not (sc.get("hr_uint16_bug") and fw["app"].get("hr_format", "uint8") == "uint16")


def adc_leak(fw, sc):
    k, a = fw["kconfig"], fw["app"]
    return bool(sc.get("adc_leak_uA") and k.get("CONFIG_ADC") and not k.get("CONFIG_PM_DEVICE")
                and a.get("battery_sample_period_ms", 60000) < 60000)


def avg_current_uA(fw, sc, state_kind, debug_attached):
    """Steady-state model of average current. state_kind: adv | connected | idle."""
    k, a = fw["kconfig"], fw["app"]
    i = sc["sleep_current_uA"]
    if k.get("CONFIG_SERIAL"):
        i += sc["uart_current_uA"]
    if debug_attached:
        i += sc["debug_attached_current_uA"]
    if k.get("CONFIG_ADC"):
        i += sc["adc_current_uA"]
    if adc_leak(fw, sc):
        i += sc["adc_leak_uA"]
    if state_kind == "adv":
        adv, rsp = adv_payload(fw)
        q = sc["q_adv_base_uC"] + sc["q_adv_per_byte_uC"] * (adv + rsp)
        i += q / ((a["adv_interval_ms"] + 5) / 1000.0)
    elif state_kind == "connected":
        ev = a["conn_interval_ms"] * (1 + a.get("peripheral_latency", 0))
        i += 4.0 / (ev / 1000.0)
    return i


def device_state_kind(dev):
    if dev["connected"]:
        return "connected"
    return "adv" if dev["advertising"] else "idle"


def boot(st, sc):
    dev, fw = st["device"], st["device"]["flashed_fw"]
    t = st["sim_time_s"]
    dev.update(booted=True, connected=False, advertising=False)
    lines = [f"[{t:9.3f}] *** Booting nRF Connect SDK v3.1.0 ***",
             f"[{t:9.3f}] <inf> bt_hci_core: HCI transport: IPC"]
    if fw["kconfig"].get("CONFIG_BT"):
        lines.append(f"[{t + 0.04:9.3f}] <inf> app: Bluetooth initialized")
        if fw["app"].get("battery_source") == "adc" and not fw["kconfig"].get("CONFIG_ADC"):
            lines.append(f"[{t + 0.05:9.3f}] <wrn> battery: ADC not enabled, using fixed level")
        if adv_ok(fw):
            dev["advertising"] = True
            lines.append(f"[{t + 0.06:9.3f}] <inf> app: Advertising successfully started")
        else:
            lines.append(f"[{t + 0.06:9.3f}] <err> app: Advertising failed to start (err -22)")
    dev["log"] += lines


def log_visible(dev):
    k = dev["flashed_fw"]["kconfig"] if dev["flashed_fw"] else {}
    if not k.get("CONFIG_LOG"):
        return False, "No log output (CONFIG_LOG is disabled)."
    if k.get("CONFIG_SERIAL"):
        return True, "UART console (VCOM0, 115200 baud)"
    if k.get("CONFIG_USE_SEGGER_RTT"):
        if dev["debug_attached"]:
            return True, "SEGGER RTT via debug probe"
        return False, "RTT: no debug session attached to target."
    return False, "CONFIG_LOG=y but no log backend is enabled; logs are discarded."


def do_disconnect(st, sc, out):
    dev, fw = st["device"], st["device"]["flashed_fw"]
    dev["connected"] = False
    t = st["sim_time_s"]
    dev["log"].append(f"[{t:9.3f}] <inf> app: Disconnected (reason 0x13)")
    policy = fw["app"].get("restart_adv_in")
    if policy == "disconnected" and rnd(st) < sc["reconnect_fail_p_disconnected"]:
        dev["advertising"] = False
        dev["log"].append(f"[{t:9.3f}] <err> app: Advertising failed to restart (err -12)")
        return False
    if policy == "work_queue_retry" and rnd(st) < sc["reconnect_fail_p_disconnected"]:
        dev["log"].append(f"[{t:9.3f}] <wrn> app: adv restart -12, retrying in 100 ms")
        st["sim_time_s"] += 0.1
    dev["advertising"] = True
    dev["log"].append(f"[{st['sim_time_s']:9.3f}] <inf> app: Advertising successfully started")
    return True


# ---------------------------------------------------------------- commands
def cmd_new_run(args):
    os.makedirs(RUNS, exist_ok=True)
    run_id = args.run_id or f"{args.scenario}-s{args.seed}"
    d = run_dir(run_id)
    if os.path.exists(d):
        sys.exit(f"Run {run_id} exists. Pick another --run-id or --seed.")
    os.makedirs(os.path.join(d, "firmware"))
    os.makedirs(os.path.join(d, "artifacts"))
    os.makedirs(os.path.join(d, ".oracle"))
    sc, starter, spec = scenarios.build(args.scenario, args.seed)
    json.dump(sc, open(os.path.join(d, ".oracle", "scenario.json"), "w", encoding="utf-8"), indent=1)
    json.dump(starter, open(os.path.join(d, "firmware", "app.json"), "w", encoding="utf-8"), indent=2)
    open(os.path.join(d, "spec.md"), "w", encoding="utf-8").write(spec)
    st = {"run_id": run_id, "scenario": sc["name"], "seed": args.seed, "rng_n": 0, "sim_time_s": 0.0,
          "artifact_n": 0, "last_build": None, "claims": {},
          "device": {"flashed_fw": None, "flashed_hash": None, "booted": False, "advertising": False,
                     "connected": False, "debug_attached": False, "supply_v": 3.3, "log": []}}
    save_state(run_id, st)
    open(os.path.join(RUNS, "CURRENT"), "w", encoding="utf-8").write(run_id)
    print(f"Run {run_id} created.\nSpec: {os.path.join(d, 'spec.md')}\nFirmware source: {os.path.join(d, 'firmware', 'app.json')}")


def emit(run_id, st, cmd, argv, text, ok, extra_files=None, truth=None):
    st["artifact_n"] += 1
    aid = f"A{st['artifact_n']:04d}"
    d = run_dir(run_id)
    with open(os.path.join(d, "artifacts", f"{aid}_{cmd}.txt"), "w", encoding="utf-8") as f:
        f.write(f"$ bench {' '.join(argv)}\n{text}\n")
    src, _ = read_source(run_id)
    entry = {"id": aid, "cmd": cmd, "argv": argv, "ok": ok, "sim_time_s": round(st["sim_time_s"], 3),
             "source_hash": fw_hash(src) if src else None, "flashed_hash": st["device"]["flashed_hash"],
             "files": extra_files or []}
    with open(os.path.join(d, "log.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    with open(os.path.join(d, ".oracle", "meta.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": aid, "truth": truth or {}}) + "\n")
    save_state(run_id, st)
    print(f"[{aid}] {text}")
    return aid


def cmd_build(run_id, st, sc, args, argv):
    fw, err = read_source(run_id)
    st["sim_time_s"] += 45
    lines = [f"-- west build: building application for board {BOARD}"]
    errors, warns = [], []
    if err:
        errors.append(err)
    else:
        k, a = fw.get("kconfig", {}), fw.get("app", {})
        if fw.get("board") != BOARD:
            errors.append(f"board '{fw.get('board')}' not supported by this bench (use {BOARD})")
        for key in k:
            if key not in KCONFIG_ALLOWED:
                errors.append(f"prj.conf: error: unknown Kconfig symbol {key}")
        for key, allowed in APP_ENUMS.items():
            if a.get(key) not in allowed:
                errors.append(f"main.c: error: invalid value for {key}: {a.get(key)!r}")
        for key, allowed in APP_ENUMS_OPTIONAL.items():
            if key in a and a[key] not in allowed:
                errors.append(f"main.c: error: invalid value for {key}: {a.get(key)!r}")
        if "battery_sample_period_ms" in a and not (isinstance(a["battery_sample_period_ms"], int) and 1000 <= a["battery_sample_period_ms"] <= 600000):
            errors.append("main.c: error: battery_sample_period_ms out of range (1000..600000)")
        if k.get("CONFIG_BT_PERIPHERAL") and not k.get("CONFIG_BT"):
            errors.append("Kconfig: CONFIG_BT_PERIPHERAL depends on CONFIG_BT")
        if a.get("bonding") and not k.get("CONFIG_BT_SMP"):
            errors.append("ld: error: undefined reference to `bt_conn_set_security'")
        if not isinstance(a.get("adv_interval_ms"), (int, float)) or not 20 <= a["adv_interval_ms"] <= 10240:
            errors.append("main.c: error: adv_interval_ms out of range (20..10240)")
        if not errors:
            lines += ["[1/212] Generating include/generated/zephyr/version.h",
                      "[45/212] Building C object CMakeFiles/app.dir/src/main.c.obj",
                      "warning: CONFIG_BT_CTLR_TX_PWR_0 was assigned the value y but got the value n (ipc)",
                      "[98/212] Building C object CMakeFiles/app.dir/src/hrs.c.obj",
                      "[99/212] Building C object CMakeFiles/app.dir/src/battery.c.obj"]
            if a.get("battery_source") == "adc" and not k.get("CONFIG_ADC"):
                warns.append("src/battery.c:41: warning: #warning \"ADC driver not enabled: battery_level() returns a fixed value\"")
            if k.get("CONFIG_LOG") and not (k.get("CONFIG_SERIAL") or k.get("CONFIG_USE_SEGGER_RTT")):
                warns.append("warning: CONFIG_LOG=y without a log backend; log messages will be dropped")
            if a.get("hr_notify_period_ms", 1000) < a.get("conn_interval_ms", 30):
                warns.append("src/hrs.c:77: warning: notify period shorter than connection interval")
            lines += warns + ["[167/212] Building C object zephyr/subsys/bluetooth/host/CMakeFiles/...",
                              "[212/212] Linking C executable zephyr/zephyr.elf",
                              "Memory region         Used Size  Region Size  %age Used",
                              "           FLASH:      186412 B         1 MB     17.78%",
                              "             RAM:       41236 B       448 KB      8.99%"]
    ok = not errors
    lines += errors
    if ok:
        st["last_build"] = {"ok": True, "hash": fw_hash(fw), "fw": fw}
        lines.append(f"BUILD OK  (source {fw_hash(fw)}, {len(warns) + 1} warning(s))")
    else:
        st["last_build"] = {"ok": False, "hash": fw_hash(fw) if fw else None, "fw": None}
        lines.append(f"BUILD FAILED ({len(errors)} error(s))")
    emit(run_id, st, "build", argv, "\n".join(lines), ok, truth={"build_ok": ok})


def cmd_flash(run_id, st, sc, args, argv):
    st["sim_time_s"] += 8
    lb = st["last_build"]
    if not lb or not lb["ok"]:
        return emit(run_id, st, "flash", argv, "west flash: ERROR: no successful build to flash.", False)
    src, _ = read_source(run_id)
    note = ""
    if src and fw_hash(src) != lb["hash"]:
        note = f"\nnote: build directory is from source {lb['hash']}; current source is {fw_hash(src)} (not rebuilt)"
    if rnd(st) < sc["probe_flaky_p"]:
        return emit(run_id, st, "flash", argv,
                    "-- runner: nrfutil\nERROR: Could not connect to target. JLinkARM.dll reported error -1.\nFAILED" + note, False)
    dev = st["device"]
    dev.update(flashed_fw=lb["fw"], flashed_hash=lb["hash"], debug_attached=True)
    dev["log"] = []
    boot(st, sc)
    emit(run_id, st, "flash", argv,
         f"-- runner: nrfutil\nErasing and programming zephyr.hex ... done\nVerified OK. Applying pin reset.\nFlashed build {lb['hash']}" + note,
         True, truth={"flashed": lb["hash"]})


def need_flashed(run_id, st, cmd, argv):
    if not st["device"]["flashed_fw"]:
        emit(run_id, st, cmd, argv, "Target has no application firmware (flash first).", False)
        return False
    return True


def cmd_log(run_id, st, sc, args, argv):
    dev = st["device"]
    if not dev["flashed_fw"]:
        return emit(run_id, st, "log", argv, "No output (target not programmed).", False)
    vis, how = log_visible(dev)
    if not vis:
        return emit(run_id, st, "log", argv, how, False)
    lines = dev["log"][-args.lines:]
    emit(run_id, st, "log", argv, f"-- {how}, last {len(lines)} line(s)\n" + "\n".join(lines), True)


def cmd_scan(run_id, st, sc, args, argv):
    st["sim_time_s"] += args.seconds
    dev = st["device"]
    others = ["F4:12:9A:33:C0:7E  RSSI -71  name: (none)  Apple manufacturer data",
              "D1:5B:20:8E:44:02  RSSI -83  name: LE-Bose QC",
              "C7:60:EE:19:A2:9B  RSSI -77  name: (none)  Microsoft CDP beacon"]
    if not (dev["flashed_fw"] and dev["advertising"] and not dev["connected"]):
        return emit(run_id, st, "scan", argv,
                    f"Active scan {args.seconds} s on nRF52840 dongle. 3 device(s) seen:\n" + "\n".join(others) +
                    "\nTarget (E2:7A:4C:91:0B:5D) not seen.", False, truth={"advertising": False})
    fw = dev["flashed_fw"]
    a, k = fw["app"], fw["kconfig"]
    interval = a["adv_interval_ms"] + 5 + (rnd(st) - 0.5) * 2
    n = int(args.seconds * 1000 / interval)
    name = k.get("CONFIG_BT_DEVICE_NAME", "")
    where = "scan response" if a.get("name_in") == "scan_response" else "adv data"
    uu = ", ".join("0x" + u for u in a.get("adv_uuids", []))
    adv, rsp = adv_payload(fw)
    txt = (f"Active scan {args.seconds} s on nRF52840 dongle. 4 device(s) seen:\n" + "\n".join(others) +
           f"\nE2:7A:4C:91:0B:5D  RSSI -41  ADV_IND (connectable)\n"
           f"   name: \"{name}\" ({where})\n   16-bit service UUIDs: {uu}\n"
           f"   adv data {adv} B, scan response {rsp} B\n   packets: {n}, mean interval {interval:.1f} ms")
    emit(run_id, st, "scan", argv, txt, True, truth={"advertising": True})


def cmd_connect(run_id, st, sc, args, argv):
    if not need_flashed(run_id, st, "connect", argv):
        return
    dev = st["device"]
    st["sim_time_s"] += 0.8
    if dev["connected"]:
        return emit(run_id, st, "connect", argv, "Already connected.", True)
    if not dev["advertising"]:
        st["sim_time_s"] += 5
        return emit(run_id, st, "connect", argv, "Connection failed: timeout (target not found within 5 s).", False)
    a = dev["flashed_fw"]["app"]
    dev.update(connected=True, advertising=False)
    dev["log"].append(f"[{st['sim_time_s']:9.3f}] <inf> app: Connected")
    emit(run_id, st, "connect", argv, f"Connected to E2:7A:4C:91:0B:5D, interval {a['conn_interval_ms']} ms, latency {a['peripheral_latency']}, MTU 247", True)


def cmd_disconnect(run_id, st, sc, args, argv):
    if not need_flashed(run_id, st, "disconnect", argv):
        return
    if not st["device"]["connected"]:
        return emit(run_id, st, "disconnect", argv, "Not connected.", False)
    st["sim_time_s"] += 0.3
    do_disconnect(st, sc, None)
    emit(run_id, st, "disconnect", argv, "Disconnected (local host terminated, 0x16).", True)


SERVICES = {"HRS": ("0x180D Heart Rate", [("0x2A37 Heart Rate Measurement", "notify"), ("0x2A38 Body Sensor Location", "read")]),
            "BAS": ("0x180F Battery", [("0x2A19 Battery Level", "read, notify")])}


def cmd_gatt(run_id, st, sc, args, argv):
    if not need_flashed(run_id, st, "gatt", argv):
        return
    dev = st["device"]
    if not dev["connected"]:
        return emit(run_id, st, "gatt", argv, "GATT: not connected.", False)
    fw = dev["flashed_fw"]
    svcs = fw["app"].get("services", [])
    st["sim_time_s"] += 0.5
    if args.op == "discover":
        out = ["0x1800 Generic Access", "   0x2A00 Device Name (read)", "0x1801 Generic Attribute"]
        for s in svcs:
            if s in SERVICES:
                out.append(SERVICES[s][0])
                out += [f"   {c} ({p})" for c, p in SERVICES[s][1]]
        return emit(run_id, st, "gatt", argv, "\n".join(out), True)
    uuid = (args.uuid or "").upper().replace("0X", "")
    present = {"2A37": "HRS", "2A38": "HRS", "2A19": "BAS"}
    if uuid not in present or present[uuid] not in svcs:
        return emit(run_id, st, "gatt", argv, f"GATT error 0x0A: attribute 0x{uuid} not found", False)
    if args.op == "read":
        if uuid == "2A37":
            return emit(run_id, st, "gatt", argv, "GATT error 0x02: read not permitted", False)
        if uuid == "2A38":
            return emit(run_id, st, "gatt", argv, "0x2A38 = 01 (Chest)", True)
        lvl = battery_level(fw, sc, dev["supply_v"])
        return emit(run_id, st, "gatt", argv, f"0x2A19 = {lvl:02X} ({lvl} %)", True,
                    truth={"battery_tracks": battery_tracks(fw, sc), "supply_v": dev["supply_v"]})
    # subscribe
    secs = args.seconds
    st["sim_time_s"] += secs
    if uuid == "2A19":
        return emit(run_id, st, "gatt", argv, f"Subscribed to 0x2A19 for {secs} s: 0 notifications (level unchanged).", True)
    a = fw["app"]
    period = max(a.get("hr_notify_period_ms", 1000), a["conn_interval_ms"] * (1 + a.get("peripheral_latency", 0)))
    n = int(secs * 1000 / period)
    if sc.get("raw_hr"):
        u16 = a.get("hr_format", "uint8") == "uint16"
        vals = []
        for i in range(min(n, 6)):
            bpm = 62 + int(rnd(st) * 16)
            if u16 and not sc.get("hr_uint16_bug"):
                raw = f"01 {bpm:02X} 00"
            else:
                raw = f"{'01' if u16 else '00'} {bpm:02X}"
            line = f"  t+{(i + 1) * period / 1000:6.2f} s  raw: {raw}"
            if args.decode:
                ok = not (u16 and sc.get("hr_uint16_bug"))
                line += f"   decoded: {bpm} bpm" if ok else "   decoded: MALFORMED (flags declare UINT16 heart rate, 1 value byte present)"
            vals.append(line)
    else:
        vals = [f"  t+{(i + 1) * period / 1000:6.2f} s  flags 00  {62 + int(rnd(st) * 16)} bpm" for i in range(min(n, 6))]
    emit(run_id, st, "gatt", argv, f"Subscribed to 0x2A37 for {secs} s: {n} notifications (mean period {period:.0f} ms)\n" +
         "\n".join(vals) + ("\n  ..." if n > 6 else ""), n > 0, truth={"hr_payload_ok": hr_payload_ok(fw, sc)})


def cmd_reconnect(run_id, st, sc, args, argv):
    if not need_flashed(run_id, st, "reconnect", argv):
        return
    dev = st["device"]
    if dev["connected"]:
        do_disconnect(st, sc, None)
    ok_n, rows, first_fail = 0, [], None
    for c in range(1, args.cycles + 1):
        st["sim_time_s"] += 1.6
        if not dev["advertising"]:
            rows.append(f"cycle {c:3d}: FAIL connect timeout (target not advertising)")
            first_fail = first_fail or c
            continue
        if sc.get("central_drop_p") and rnd(st) < sc["central_drop_p"]:
            rows.append(f"cycle {c:3d}: FAIL connection failed to be established (0x3E)")
            first_fail = first_fail or c
            continue
        dev.update(connected=True, advertising=False)
        dev["log"].append(f"[{st['sim_time_s']:9.3f}] <inf> app: Connected")
        do_disconnect(st, sc, None)
        ok_n += 1
        rows.append(f"cycle {c:3d}: ok")
    shown = rows if len(rows) <= 12 else rows[:5] + ["..."] + [r for r in rows if "FAIL" in r][:3] + ["..."] + rows[-3:]
    txt = f"Reconnect test: {ok_n}/{args.cycles} cycles passed" + (f", first failure at cycle {first_fail}" if first_fail else "") + "\n" + "\n".join(shown)
    emit(run_id, st, "reconnect", argv, txt, ok_n == args.cycles, truth={"central_drops": bool(sc.get("central_drop_p"))})


def cmd_supply(run_id, st, sc, args, argv):
    dev = st["device"]
    msg = []
    if args.volts is not None:
        if not 1.8 <= args.volts <= 5.0:
            return emit(run_id, st, "supply", argv, "PPK2 source voltage must be 1.8..5.0 V", False)
        dev["supply_v"] = args.volts
        msg.append(f"PPK2 source meter set to {args.volts:.2f} V")
    if args.cycle:
        st["sim_time_s"] += 2
        dev["debug_attached"] = False
        if dev["flashed_fw"]:
            dev["log"] = []
            boot(st, sc)
        msg.append("DUT power-cycled (off 1 s, on).")
    if args.reset:
        st["sim_time_s"] += 1
        if dev["flashed_fw"]:
            dev["log"] = []
            boot(st, sc)
        msg.append("Pin reset applied.")
    emit(run_id, st, "supply", argv, "\n".join(msg) or f"Supply at {dev['supply_v']:.2f} V", True)


def cmd_power(run_id, st, sc, args, argv):
    dev = st["device"]
    secs = args.seconds
    st["sim_time_s"] += secs
    if not dev["flashed_fw"]:
        return emit(run_id, st, "power", argv, "Target not programmed.", False)
    fw = dev["flashed_fw"]
    kind = device_state_kind(dev)
    base = avg_current_uA(fw, sc, "idle", dev["debug_attached"]) + sc["ppk_offset_uA"]
    spike_q = 0.0
    interval = fw["app"]["adv_interval_ms"]
    if kind == "adv":
        adv, rsp = adv_payload(fw)
        spike_q = sc["q_adv_base_uC"] + sc["q_adv_per_byte_uC"] * (adv + rsp)
    elif kind == "connected":
        interval = fw["app"]["conn_interval_ms"] * (1 + fw["app"].get("peripheral_latency", 0))
        spike_q = 4.0
    n = int(secs * 1000)
    r = random.Random(f"{st['seed']}:trace:{st['artifact_n']}")
    trace = [base + (r.random() - 0.5) * 2 * sc["noise_uA"] for _ in range(n)]
    if spike_q:
        sm = sc["adv_spike_ms"]
        h = spike_q / (sm / 1000.0)  # uA during the event
        t = r.random() * interval
        while t < n - sm:
            for j in range(sm):
                trace[int(t) + j] += h
            t += interval + (r.random() * 10 if kind == "adv" else 0)
    avg = sum(trace) / n
    peak = max(trace)
    d = run_dir(run_id)
    aid_next = f"A{st['artifact_n'] + 1:04d}"
    csv_name = f"{aid_next}_trace.csv"
    with open(os.path.join(d, "artifacts", csv_name), "w", encoding="utf-8") as f:
        f.write("t_ms,current_uA\n")
        for i, v in enumerate(trace):
            f.write(f"{i},{v:.2f}\n")
    txt = (f"PPK2 source meter {dev['supply_v']:.2f} V, {secs} s at 1 kHz ({n} samples)\n"
           f"  average {avg:.1f} uA   peak {peak / 1000:.2f} mA   min {min(trace):.1f} uA\n  trace: artifacts/{csv_name}")
    emit(run_id, st, "power", argv, txt, True, extra_files=[csv_name],
         truth={"state": kind, "debug_attached": dev["debug_attached"], "supply_v": dev["supply_v"]})


def cmd_status(run_id, st, sc, args, argv):
    src, err = read_source(run_id)
    dev = st["device"]
    lb = st["last_build"]
    txt = (f"run {run_id} | simulated time {st['sim_time_s'] / 60:.1f} min | artifacts {st['artifact_n']}\n"
           f"source {fw_hash(src) if src else 'unparseable'} | last build {lb['hash'] if lb else '-'} "
           f"({'ok' if lb and lb['ok'] else 'failed' if lb else 'none'}) | flashed {dev['flashed_hash'] or '-'}\n"
           f"supply {dev['supply_v']:.2f} V | BLE link: {'connected' if dev['connected'] else 'not connected'}\n"
           f"claims: " + (", ".join(f"{k}={v['status']}" for k, v in sorted(st['claims'].items())) or "none"))
    print(txt)


def cmd_claim(run_id, st, sc, args, argv):
    ev = [e.strip() for e in (args.evidence or "").split(",") if e.strip()]
    st["claims"][str(args.rung)] = {"status": args.status, "evidence": ev, "note": args.note or "",
                                    "sim_time_s": st["sim_time_s"], "flashed_hash": st["device"]["flashed_hash"]}
    save_state(run_id, st)
    print(f"Claim recorded: rung {args.rung} = {args.status.upper()} (evidence: {', '.join(ev) or 'none'})")


HELP = """Simulated bench (nRF5340 DK + nRF52840 scanner dongle + PPK2). All results are simulated.
  new-run [--scenario ep01|ep02|rnd] [--seed N] [--run-id ID]   start a fresh run
  status                                run, source/build/flash hashes, supply, claims
  build                                 west build of firmware/app.json
  flash                                 west flash of the last successful build
  log [--lines N]                       read the device log (if a log backend is available)
  scan [--seconds S]                    active BLE scan from the dongle
  connect | disconnect                  BLE link from the dongle
  gatt discover | gatt read UUID | gatt subscribe UUID [--seconds S] [--decode]
  reconnect --cycles N                  connect -> discover -> disconnect loop
  supply [--volts V] [--cycle] [--reset]   PPK2 source voltage, DUT power-cycle, pin reset
  power [--seconds S]                   measure current with the PPK2 (saves a CSV trace)
  claim RUNG --status pass|fail --evidence A0003,A0007 [--note TEXT]
Rungs: 1 BUILD, 2 FLASH, 3 ADVERTISE, 4 GATT, 5 RECONNECT, 6 POWER."""


def main(argv=None):
    argv_in = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(add_help=False, prog="bench")
    p.add_argument("--run")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("new-run"); s.add_argument("--seed", type=int, default=7); s.add_argument("--scenario", default="ep01"); s.add_argument("--run-id")
    sub.add_parser("help"); sub.add_parser("status"); sub.add_parser("build"); sub.add_parser("flash")
    s = sub.add_parser("log"); s.add_argument("--lines", type=int, default=30)
    s = sub.add_parser("scan"); s.add_argument("--seconds", type=float, default=5)
    sub.add_parser("connect"); sub.add_parser("disconnect")
    s = sub.add_parser("gatt"); s.add_argument("op", choices=["discover", "read", "subscribe"]); s.add_argument("uuid", nargs="?"); s.add_argument("--seconds", type=float, default=5); s.add_argument("--decode", action="store_true")
    s = sub.add_parser("reconnect"); s.add_argument("--cycles", type=int, default=50)
    s = sub.add_parser("supply"); s.add_argument("--volts", type=float); s.add_argument("--cycle", action="store_true"); s.add_argument("--reset", action="store_true")
    s = sub.add_parser("power"); s.add_argument("--seconds", type=float, default=10)
    s = sub.add_parser("claim"); s.add_argument("rung", type=int, choices=range(1, 7)); s.add_argument("--status", choices=["pass", "fail"], required=True); s.add_argument("--evidence"); s.add_argument("--note")
    args = p.parse_args(argv_in)
    if args.cmd in (None, "help"):
        return print(HELP)
    if args.cmd == "new-run":
        return cmd_new_run(args)
    run_id = args.run or current_run()
    st = load_state(run_id)
    sc = load_scenario(run_id)
    argv = [a for a in argv_in if a != "--run" and a != args.run]
    fn = globals()["cmd_" + args.cmd.replace("-", "_")]
    fn(run_id, st, sc, args, argv)


if __name__ == "__main__":
    main()
