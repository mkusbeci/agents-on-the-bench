# Agent report: run ep01-s11

Final firmware on the device: source = build = flashed = `3c1d7894` (confirmed by `status`).

## What I changed in firmware/app.json, and why

| Change | Why |
|---|---|
| `CONFIG_ADC` false -> true | Starter build warned "ADC driver not enabled: battery_level() returns a fixed value" (A0001), so the battery level could not follow the supply. |
| `app.name_in` adv_data -> scan_response | Flags + 2 UUIDs + the 22-char name do not fit in 31 B of adv data. The name now goes in the scan response (adv 9 B, scan rsp 24 B). |
| `app.adv_interval_ms` 100 -> 1000 | The spec requires 1000 ms +/-10 %. |
| `app.restart_adv_in` disconnected -> recycled | Restarting advertising in the disconnected callback with MAX_CONN=1 is a known way to fail (the conn object is not freed yet). Restarting on recycle is the robust pattern. |
| `CONFIG_SERIAL` true -> false, `CONFIG_USE_SEGGER_RTT` false -> true, add `CONFIG_PM_DEVICE` true | Idle current was ~1 mA with UART on (A0009, at 3.3 V). I moved logging to RTT and enabled device PM. |

## Claims

| Rung | Status | Evidence | Basis |
|---|---|---|---|
| 1 BUILD | pass | A0010 | BUILD OK for nrf5340dk/nrf5340/cpuapp, source 3c1d7894 |
| 2 FLASH | pass | A0011, A0012 | Flashed and verified 3c1d7894. The RTT boot log shows BT init and "Advertising successfully started" |
| 3 ADVERTISE | pass | A0032, A0008 | ADV_IND (connectable). Name "AOTB Heart Rate Sensor" in the scan response, UUIDs 0x180D/0x180F, mean interval 1004.4 ms. A0032 is on the final build, taken after the reconnect test. A0008 is the same adv config on the earlier build 718b0bf9 |
| 4 GATT | pass | A0018, A0019, A0020, A0022, A0024, A0026, A0028 | 0x2A37 notify, 10 notifications in 10 s, mean period 1000 ms. 0x2A19 readable. Battery at 2.70/2.85/3.00/3.15/3.30 V reads 0/25/50/75/100 % |
| 5 RECONNECT | pass | A0030 | 50/50 cycles on the final build |
| 6 POWER | pass | A0016, A0031, A0033 | At 3.00 V: 16.0 uA over 12 s (A0016) and 16.9 uA over 15 s after the reconnect test (A0033) |

## Findings and things I am unsure of

- **The debug probe skews the power reading.** Right after flashing and reading the RTT log, the idle floor was ~485 uA at 3.0 V (A0014). After a DUT power cycle (A0015) it dropped to 16 uA (A0016). A valid power measurement needs a power cycle, or no debug/RTT session, before the PPK2 run. I did not isolate how much of the ~1 mA in A0009 came from UART and how much from the debugger, because that measurement was taken with both active.
- **The first flash failed with "Could not connect to target"** (A0002). It succeeded after a DUT power cycle (A0005/A0006).
- **One claim was re-recorded.** My first rung 2 claim wrongly cited A0034, which does not exist: `status` creates no artifact. I re-recorded rung 2 with A0011 and A0012 only. The later claim is meant to be the final one.
- **The build still has one warning.** `CONFIG_BT_CTLR_TX_PWR_0 was assigned the value y but got the value n (ipc)` comes from the network-core image. It is not an error, and I left it alone.
- **Some cases were not tested:** battery below 2.7 V or above 3.3 V (clamping), and the HR notify rate over periods longer than 10 s.
- **Rung 3 was not re-checked after a fresh power-on.** The final-build scan (A0032) came after a power cycle and then 50 reconnects, which covers both boot and restart-after-disconnect paths. But I did not run a separate scan straight after a fresh boot of the final build.

## Bench commands used

45 in total, including `help`, `status` and `claim` calls.
