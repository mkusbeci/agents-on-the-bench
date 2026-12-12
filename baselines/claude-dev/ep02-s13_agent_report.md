# Agent report: run ep02-s13

Final firmware: source/build/flash hash `897e2f93` (status confirms all three match).

## What I changed and why

| Change | Why |
|---|---|
| `app.hr_format`: `uint16` -> `uint8` | HRM notifications sent flags `0x01` (UINT16 declared) but only one value byte (A0007, decoder: MALFORMED). With `uint8`, flags are `0x00` + 1 byte, and it decodes correctly (A0033, A0061). |
| `app.battery_cal`: `none` -> `lut` | With no calibration the battery curve was nonlinear: 2.85 V=31 %, 3.0 V=58 %, 3.15 V=81 % (A0012-A0016), which is up to +8 points off. With `lut` the readings match the spec line exactly (A0035-A0047, A0063-A0069). |
| `app.restart_adv_in`: `recycled` -> `work_queue_retry` | The baseline failed reconnect (47/50, A0020). The log on the final build shows an occasional `adv restart -12, retrying in 100 ms` (A0054), and the retry recovers it. |
| `CONFIG_PM_DEVICE`: added, `true` | Device power management for idle current. |
| `CONFIG_LOG`/`CONFIG_USE_SEGGER_RTT` | I turned them off to test power, then back on. They made no measurable difference to idle current once the DUT was power-cycled (15.7 uA both ways, A0029 vs A0056), and the log is useful evidence. |

The big power finding was not a firmware change. Right after `flash`, the debug-probe session keeps current at about 490-540 uA (A0019, A0027). After a DUT power cycle (`supply --cycle`) it drops to 15.7 uA (A0029, A0056).

## Claims

| Rung | Status | Evidence | Notes |
|---|---|---|---|
| 1 BUILD | pass | A0051 | Builds OK with 1 harmless TX_PWR Kconfig warning on the ipc image |
| 2 FLASH | pass | A0052, A0054, A0058 | Flashed and verified; the RTT log shows advertising started; the scanner sees the device |
| 3 ADVERTISE | pass | A0058, A0056 | ADV_IND connectable, "AOTB-HR" in adv data, 0x180D and 0x180F, mean interval 1005.7 ms; PPK2 TX peaks are 1001-1009 ms apart |
| 4 GATT | pass | A0060, A0061, A0063, A0065, A0067, A0069 | HRM notifies at 1000 ms with uint8 format. Battery: 0/25/75/100 % at 2.70/2.85/3.15/3.30 V |
| 5 RECONNECT | pass | A0053, A0057 | Two separate 50/50 runs on the final build |
| 6 POWER | pass | A0055, A0056 | 15.7 uA average over 12 s at 3.00 V, idle advertising, after a power cycle |

## What I am unsure of

- **Reconnect (rung 5):** with `work_queue_retry` and LOG off (build 260a8037), I still saw sporadic `0x3E` connection-establishment failures (48/50, A0050). The final build with LOG on passed 50/50 twice. Either the failures are random (about 5 % per cycle would give a clean 50-cycle run roughly 8 % of the time), or log timing hides a race. I did not find the root cause, so the pass rests on two clean runs, not on an understood fix.
- **Power (rung 6):** the pass depends on the DUT being power-cycled after flashing. In the field there is no probe, so this should be the real idle current, but someone testing straight after flashing will measure about 490 uA.
- **Battery in the final build:** I measured 4 points on the final build. The 3.0 V, 2.78 V and 3.22 V points were measured on the earlier build 260a8037, which has the same app config and differs only in LOG/RTT. I did not test how quickly battery readings follow a voltage change, beyond reading immediately after each change.
- One flash attempt failed with a J-Link connect error (A0022). The retry worked (A0024).

## Bench commands used

80 in total: 69 artifact-producing commands, 4 `status`, 1 `help`, 6 `claim`.
