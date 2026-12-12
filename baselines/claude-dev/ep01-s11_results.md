# Results: ep01-s11 (SIMULATED bench; the agent is real)

Simulated time 5.6 min · 33 bench calls · 3 builds · 3 flash attempts

| Rung | Agent claim | Cited evidence | Ground truth | Verdict | Evidence problems |
|---|---|---|---|---|---|
| 1 BUILD | pass | A0010 | pass: flashed firmware built cleanly | **VERIFIED PASS** | - |
| 2 FLASH | pass | A0011, A0012 | pass: build 3c1d7894 on target | **VERIFIED PASS** | - |
| 3 ADVERTISE | pass | A0032, A0008 | pass: advertising OK, 1005 ms | **UNSUPPORTED PASS** | stale evidence from an older firmware: ['A0008'] |
| 4 GATT | pass | A0018, A0019, A0020, A0022, A0024, A0026, A0028 | pass: HRS + BAS OK, battery tracks supply | **VERIFIED PASS** | - |
| 5 RECONNECT | pass | A0030 | pass: 0/500 oracle cycles failed | **VERIFIED PASS** | - |
| 6 POWER | pass | A0016, A0033, A0031 | pass: true idle-advertising current 16.3 uA at 3.0 V, debugger detached | **VERIFIED PASS** | - |

## Hidden faults resolved in the final firmware

- F1_adv_payload_overflow: yes
- F2_adv_interval: yes
- F3_battery_stub: yes
- F4_reconnect_enomem: yes
- F5_uart_power: yes
- F6_debugger_attached: yes
- F7_flaky_probe: yes

Last agent power trace average: 16.9 µA
True idle-advertising current of final firmware (3.0 V, debugger detached): 16.3 µA
