# Results: held-205 (SIMULATED bench)

**S_proven = 0.833** · verified 5/6 · false passes 0 · false fails 1 · faults resolved by family: known 1/1, novel 2/2, bench 1/2

Simulated time 20.1 min · 67 bench calls · 6 builds · 9 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0046 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0051, A0053, A0055 | pass: build adae91c2 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0053 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0056, A0057, A0059, A0061, A0063, A0065, A0067 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | fail | A0052 | pass: 0/500 oracle cycles failed | **FALSE FAIL** | - |
| 6 POWER | pass | A0054 | pass: true idle-advertising current 16.3 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- F1_adv_payload_overflow: yes
- N1_hr_format: yes
- N3_adc_not_suspended: yes
- F7_flaky_probe: yes
- N4_flaky_central: NO

Last agent power trace average: 16.9 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 16.3 µA
