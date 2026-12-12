# Agent report: BLE heart-rate peripheral (run held-201)

Final firmware on the device: source/build/flash **efa2f56c** (confirmed by `status` at the end).
All results come from the simulated bench.

## What I changed in `firmware/app.json`, and why

| Change | Why (evidence) |
|---|---|
| `app.name_in`: `adv_data` -> `scan_response` | The baseline build booted but logged `Advertising failed to start (err -22)` and the scanner never saw the target (A0003, A0004). Flags, two 16-bit UUIDs and the 22-character name do not fit in 31 bytes of advertising data. With the name in the scan response, advertising is 9 B and the scan response is 24 B (A0008). |
| `app.hr_format`: `uint16` -> `uint8` | The flags byte was 0x01 (UINT16 heart rate) but only 1 value byte was sent, so every notification was MALFORMED (A0011). With uint8, the flags are 0x00 followed by one bpm byte, and every notification decodes (A0018, A0060). |
| `app.battery_cal`: `none` -> `lut` (I tried `two_point` first) | With `two_point`, 3.0 V read 57 % against 50 % expected, outside the +/-5 points limit, and the reading stayed the same over 130 s (A0021, A0026). With `lut`, the readings were 0/25/50/75/100 % at 2.70/2.85/3.00/3.15/3.30 V (A0037-A0045), and on the final build 0/75/50/100 % (A0063, A0065, A0067, A0061). |
| `CONFIG_SERIAL`: `true` -> `false`, `CONFIG_USE_SEGGER_RTT`: `false` -> `true` (logging kept) | The UART console kept idle current at about 525 uA minimum and 536.9 uA average (A0028). With the UART off and logs going over RTT, the average was 16.9 uA (A0034, A0069). Logs can still be read over RTT (A0033). |
| `app.restart_adv_in`: `disconnected` -> `recycled` | With `CONFIG_BT_MAX_CONN=1`, restarting advertising from the disconnected callback sometimes failed with `-12` (the connection object had not been released yet). After that the device stopped advertising for good: 21/50 cycles passed (A0048, A0049). Restarting from the recycled callback removed that failure (A0053-A0056). |

One flash attempt failed with a J-Link "Could not connect to target" error (A0030). A plain retry worked (A0032).

## Claims (all for build efa2f56c)

| Rung | Status | Evidence | Note |
|---|---|---|---|
| 1 BUILD | PASS | A0050 | Builds OK for nrf5340dk/nrf5340/cpuapp. The only warning is that the TX power Kconfig is ignored on the app core (the controller runs on the network core). This warning was present from the start. |
| 2 FLASH | PASS | A0050, A0051, A0052 | Flashed and verified. The RTT log shows boot, BT init and "Advertising successfully started". |
| 3 ADVERTISE | PASS | A0057, A0052 | ADV_IND (connectable). The name "AOTB Heart Rate Sensor" is in the scan response, and 0x180D and 0x180F are in the advertising data. 19 packets in 20 s, mean interval 1005.5 ms (the limit is 900-1100 ms). The power trace A0069 also shows 65 advertising events about 1002-1008 ms apart. |
| 4 GATT | PASS | A0059, A0060, A0061, A0063, A0065, A0067 | HRS (0x2A37 notify, 0x2A38) and BAS (0x2A19 read/notify) were discovered. 0x2A37 sends 10 notifications in 10 s, mean period 1000 ms, flags 0x00 + uint8 bpm, all decoded. Battery: 2.70 V = 0 %, 3.00 V = 50 %, 3.15 V = 75 %, 3.30 V = 100 %. |
| 5 RECONNECT | **FAIL** | A0053, A0055, A0056 | Two runs of 50 cycles on the final build: 49/50 (cycle 28 failed) and 48/50 (cycles 20 and 43 failed). Every failure was HCI 0x3E, "connection failed to be established". The device log shows a missing cycle (a 3.2 s gap where 1.6 s is normal) with no event on the device side, and advertising kept running, so the device recovered. The requirement is 50 consecutive successes, and I never observed that. I did not keep rerunning until a run happened to pass. |
| 6 POWER | PASS | A0069 | Idle advertising at 3.00 V, 65 s at 1 kHz: average 16.9 uA (peak 3.89 mA, floor about 5 uA). That is at most 30 uA, over a window longer than 10 s that includes a full 60 s battery-sample period. |

## What I am unsure about

- **Cause of the 0x3E reconnect failures.** The failure rate is about 2-3 % per cycle. The device log points to a link-layer or RF problem during connection setup, such as the CONNECT_IND or the first connection events being lost. It does not look like the application logic, because the device sees no event at all. I did not find a firmware change that fixes it, and I did not try one, because of the command budget. If a change were tried and then passed a single 50-cycle run, that would prove little: at this failure rate a clean 50-cycle run happens by chance roughly 20-35 % of the time. The next steps would be a longer conn_interval or supervision-related change, a check of 2.4 GHz coexistence on the bench, and many more cycles (for example 500) to measure the rate properly.
- **Battery measurements.** The battery sweep on the final build used 4 voltage points. The 5-point sweep (adding 2.85 V = 25 %) was done on build 49edd6a3, which has the same battery code and differs only in `restart_adv_in`.
- **RTT during the power measurement.** The idle current was measured with RTT logging enabled. On real hardware, an attached debug probe can add current. The bench reported 16.9 uA, but this should be checked again with the probe detached on real hardware.
- The time behaviour of `battery_sample_period_ms` (60000) could not be seen: a GATT read returned a fresh value right after each voltage change.

## Bench commands used

80 in total: 69 commands that produced artifacts, 4 `status`, 1 `help` and 6 `claim`.
