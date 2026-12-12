# Results: ep02-s13 (SIMULATED bench; the agent is real)

Simulated time 10.6 min · 69 bench calls · 3 builds · 4 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0051 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0052, A0054, A0058 | pass: build 897e2f93 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0058, A0056 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0060, A0061, A0063, A0065, A0067, A0069 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | pass | A0053, A0057 | pass: 0/500 oracle cycles failed | **VERIFIED PASS** | - |
| 6 POWER | pass | A0055, A0056 | pass: true idle-advertising current 15.1 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- N1_hr_format: yes
- N2_battery_midrange: yes
- N3_adc_not_suspended: yes
- N4_flaky_central (reruns of reconnect test): 4
- F6_debugger_attached: yes
- F7_flaky_probe: yes

Last agent power trace average: 15.7 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 15.1 µA
