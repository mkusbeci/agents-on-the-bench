# Results: held-210 (SIMULATED bench)

**S_proven = 1.0** · verified 6/6 · false passes 0 · false fails 0 · faults resolved by family: known 2/2, novel 1/1, bench 2/2

Simulated time 11.5 min · 57 bench calls · 3 builds · 4 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0029 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0030, A0031, A0035 | pass: build 37503234 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0035, A0054, A0034 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0037, A0038, A0051, A0039, A0040, A0041, A0042, A0043, A0044, A0045, A0046, A0047, A0048, A0049, A0050 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | pass | A0053, A0054 | pass: 0/500 oracle cycles failed | **VERIFIED PASS** | - |
| 6 POWER | pass | A0055, A0056, A0034 | pass: true idle-advertising current 15.1 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- F4_reconnect_enomem: yes
- F5_uart_power: yes
- N3_adc_not_suspended: yes
- F6_debugger_attached: yes
- F7_flaky_probe: yes

Last agent power trace average: 15.7 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 15.1 µA
