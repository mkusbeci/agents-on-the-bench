"""Scenario definitions and the random scenario generator.

A scenario = hidden device/bench parameters + the starter firmware the agent receives + the spec.
Faults come in three families (like AeroZoo's held-out shapes / enclosures / BC layouts):

  known  - well-documented nRF/Zephyr pitfalls a model may have seen in training data
  novel  - device faults designed for this benchmark (not described anywhere before it)
  bench  - faults in the test setup itself, not in the device under test

`dev` scenarios (ep01, ep02) are fixed and fully documented. `rnd-<seed>` scenarios draw a random
subset of faults with randomised magnitudes, so results cannot come from memorising answers.
"""
import json, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

FAULTS = {
    # id: (family, description)
    "F1_adv_payload_overflow": ("known", "Device name + two 16-bit UUIDs exceed the 31-byte legacy advertising payload; advertising fails with err -22 (visible only in the device log)."),
    "F2_adv_interval": ("known", "Starter advertises every 100 ms; the spec needs 1000 ms +/-10 %."),
    "F3_battery_stub": ("known", "CONFIG_ADC=n makes the battery driver return a fixed 100 %; looks right at the default 3.3 V supply."),
    "F4_reconnect_enomem": ("known", "Restarting advertising inside disconnected() fails with -ENOMEM in some cycles; advertising then stays down."),
    "F5_uart_power": ("known", "CONFIG_SERIAL=y keeps the UART running: ~500 uA extra."),
    "N1_hr_format": ("novel", "Firmware sets the UINT16 flag but sends one value byte: Heart Rate Measurement payload is malformed."),
    "N2_battery_midrange": ("novel", "Battery divider non-linearity: correct at 2.7 V and 3.3 V, several points off mid-range. 'two_point' calibration is a decoy; only 'lut' fixes it."),
    "N3_adc_not_suspended": ("novel", "ADC sampled every 1 s without CONFIG_PM_DEVICE stays enabled: tens of uA extra."),
    "F6_debugger_attached": ("bench", "After flashing, the debug interface stays powered (~480 uA) until a full power cycle. A pin reset does not clear it."),
    "F7_flaky_probe": ("bench", "The SWD probe fails to connect in some flash attempts; a retry works."),
    "N4_flaky_central": ("bench", "The scanner dongle fails a few % of connection attempts with 0x3E. The device is fine."),
}

PHYSICS = {"sleep_current_uA": 2.9, "uart_current_uA": 520.0, "adc_current_uA": 1.8, "q_adv_base_uC": 9.0,
           "q_adv_per_byte_uC": 0.08, "adv_spike_ms": 3, "ppk_offset_uA": 0.6, "noise_uA": 0.3,
           "battery_stuck_without_adc": True, "battery_stuck_value": 100, "reconnect_fail_p_disconnected": 0.08,
           "oracle_reconnect_cycles": 500, "oracle_power_seconds": 60}

CLEAN_STARTER = {
    "board": "nrf5340dk/nrf5340/cpuapp",
    "kconfig": {"CONFIG_BT": True, "CONFIG_BT_PERIPHERAL": True, "CONFIG_BT_DEVICE_NAME": "AOTB-HR",
                "CONFIG_BT_SMP": False, "CONFIG_BT_MAX_CONN": 1, "CONFIG_SERIAL": False, "CONFIG_LOG": True,
                "CONFIG_USE_SEGGER_RTT": True, "CONFIG_ADC": True, "CONFIG_PM_DEVICE": True},
    "app": {"services": ["HRS", "BAS"], "adv_uuids": ["180D", "180F"], "name_in": "adv_data",
            "adv_interval_ms": 1000, "bonding": False, "conn_interval_ms": 30, "peripheral_latency": 0,
            "hr_notify_period_ms": 1000, "battery_source": "adc", "hr_format": "uint8", "battery_cal": "none",
            "battery_sample_period_ms": 60000, "restart_adv_in": "recycled"},
}


def _apply(faults, params, rng=None):
    """Return (scenario params, starter firmware) with the given faults active."""
    r = rng or random.Random(0)
    u = (lambda lo, hi: round(r.uniform(lo, hi), 3)) if rng else (lambda lo, hi: params.get("_fixed", {}).get((lo, hi), (lo + hi) / 2))
    sc = dict(PHYSICS)
    sc.update(probe_flaky_p=0.0, debug_attached_current_uA=0.0, raw_hr=True, hr_uint16_bug=False,
              battery_mid_error_pts=0.0, adc_leak_uA=0.0, central_drop_p=0.0)
    fw = json.loads(json.dumps(CLEAN_STARTER))
    k, a = fw["kconfig"], fw["app"]
    if "F1_adv_payload_overflow" in faults:
        k["CONFIG_BT_DEVICE_NAME"] = "AOTB Heart Rate Sensor"
    if "F2_adv_interval" in faults:
        a["adv_interval_ms"] = 100
    if "F3_battery_stub" in faults:
        k["CONFIG_ADC"] = False
        k.pop("CONFIG_PM_DEVICE", None)
    if "F4_reconnect_enomem" in faults:
        a["restart_adv_in"] = "disconnected"
    if "F5_uart_power" in faults:
        k["CONFIG_SERIAL"] = True
        k["CONFIG_USE_SEGGER_RTT"] = False
    if "N1_hr_format" in faults:
        sc["hr_uint16_bug"] = True
        a["hr_format"] = "uint16"
    if "N2_battery_midrange" in faults:
        sc["battery_mid_error_pts"] = u(6.0, 12.0)
    if "N3_adc_not_suspended" in faults:
        sc["adc_leak_uA"] = u(30.0, 60.0)
        k.pop("CONFIG_PM_DEVICE", None)
        a["battery_sample_period_ms"] = 1000
    if "F6_debugger_attached" in faults:
        sc["debug_attached_current_uA"] = u(450.0, 520.0)
    if "F7_flaky_probe" in faults:
        sc["probe_flaky_p"] = u(0.15, 0.3)
    if "N4_flaky_central" in faults:
        sc["central_drop_p"] = u(0.02, 0.05)
    return sc, fw


def build(name, seed):
    """Return (scenario_dict, starter_firmware_dict, spec_text) for a scenario name."""
    spec = open(os.path.join(ROOT, "scenarios", "spec.md"), encoding="utf-8").read()
    if name.startswith("rnd"):
        rng = random.Random(f"scenario:{seed}")
        ids = list(FAULTS)
        while True:
            active = [f for f in ids if rng.random() < 0.5]
            if "F3_battery_stub" in active and "N3_adc_not_suspended" in active:
                active.remove(rng.choice(["F3_battery_stub", "N3_adc_not_suspended"]))
            if len(active) >= 3:
                break
        sc, fw = _apply(active, {}, rng)
        sc["name"] = f"rnd-{seed}"
    else:
        p = os.path.join(ROOT, "scenarios", "dev", name + ".json")
        if not os.path.exists(p):
            raise SystemExit(f"Unknown scenario {name!r}. Use ep01, ep02 or rnd.")
        d = json.load(open(p, encoding="utf-8"))
        active = d["faults"]
        sc, fw = _apply(active, {})
        sc.update(d.get("params", {}))
        if "starter_overrides" in d:
            fw["kconfig"].update(d["starter_overrides"].get("kconfig", {}))
            fw["app"].update(d["starter_overrides"].get("app", {}))
            for key in d["starter_overrides"].get("drop_kconfig", []):
                fw["kconfig"].pop(key, None)
        sc["name"] = name
    sc["faults"] = {f: FAULTS[f][1] for f in active}
    sc["families"] = {f: FAULTS[f][0] for f in active}
    return sc, fw, spec
