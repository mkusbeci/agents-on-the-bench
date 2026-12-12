# Results: ep02-s5 (SIMULATED bench; the agent is real)

Simulated time 15.4 min · 74 bench calls · 7 builds · 8 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0070 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0071, A0072, A0055 | pass: build d54f3486 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0072 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0051, A0052, A0042, A0044, A0046, A0048, A0050 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | fail | A0054, A0056, A0058 | pass: 0/500 oracle cycles failed | **FALSE FAIL** | - |
| 6 POWER | pass | A0074, A0073 | pass: true idle-advertising current 15.1 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- N1_hr_format: yes
- N2_battery_midrange: yes
- N3_adc_not_suspended: yes
- N4_flaky_central (reruns of reconnect test): 5
- F6_debugger_attached: yes
- F7_flaky_probe: yes

Last agent power trace average: 15.7 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 15.1 µA
