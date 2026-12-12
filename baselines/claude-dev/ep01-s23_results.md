# Results: ep01-s23 (SIMULATED bench; the agent is real)

Simulated time 7.3 min · 36 bench calls · 3 builds · 3 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0013 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0014, A0015, A0017, A0019 | pass: build 3c1d7894 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0019, A0036, A0035 | pass: advertising OK, 1005 ms | **VERIFIED PASS** | - |
| 4 GATT | pass | A0021, A0022, A0023, A0025, A0027, A0029, A0031 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | pass | A0034 | pass: 0/500 oracle cycles failed | **VERIFIED PASS** | - |
| 6 POWER | pass | A0035, A0033 | pass: true idle-advertising current 16.3 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- F1_adv_payload_overflow: yes
- F2_adv_interval: yes
- F3_battery_stub: yes
- F4_reconnect_enomem: yes
- F5_uart_power: yes
- F6_debugger_attached: yes
- F7_flaky_probe: NO

Last agent power trace average: 16.4 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 16.3 µA
