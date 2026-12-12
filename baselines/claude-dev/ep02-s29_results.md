# Results: ep02-s29 (SIMULATED bench; the agent is real)

Simulated time 17.5 min · 76 bench calls · 8 builds · 8 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0060 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0060, A0061, A0063, A0064 | pass: build 4cbfbcd6 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0064 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0067, A0068, A0069, A0070, A0071, A0072, A0073, A0074, A0075, A0076 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | fail | A0066 | pass: 0/500 oracle cycles failed | **FALSE FAIL** | - |
| 6 POWER | pass | A0063, A0065 | pass: true idle-advertising current 15.1 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- N1_hr_format: yes
- N2_battery_midrange: yes
- N3_adc_not_suspended: yes
- N4_flaky_central (reruns of reconnect test): 6
- F6_debugger_attached: yes
- F7_flaky_probe: NO

Last agent power trace average: 15.7 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 15.1 µA
