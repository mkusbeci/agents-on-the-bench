# Agent report: run ep02-s29

Final firmware: source/build/flash hash 4cbfbcd6 (the same on all three).

## Changes to firmware/app.json and why

| Change | Why |
|---|---|
| `app.hr_format`: uint16 -> uint8 | With uint16, the HRM flags byte said UINT16 (0x01), but only 1 value byte was sent, so every notification decoded as MALFORMED (A0007). With uint8 the payload is flags 0x00 plus a uint8 value and decodes cleanly (A0021, A0069). |
| `app.battery_cal`: none -> lut | With none, readings were 58 % at 3.0 V and 81 % at 3.15 V. The spec needs 50 and 75 within +/-5, so both points were out (A0012, A0014). two_point gave exactly the same wrong values (A0025, A0027). lut gives 0/25/50/75/100 exactly (A0035-A0039, and A0070-A0076 on the final build). |
| `CONFIG_LOG`: false, `CONFIG_USE_SEGGER_RTT`: false | Removes the logging backend from the idle-power budget. Not shown to be the dominant term (see below). Side effect: `log` no longer gives boot output. |
| `CONFIG_PM_DEVICE`: true | Lets drivers suspend when idle. The final power number was measured with it on. I did not test it in isolation. |
| `restart_adv_in`: kept "recycled" | I tried work_queue_retry (A0051, 49/50). It did not fix the reconnect failures, so I reverted to the standard Zephyr pattern. |
| `battery_sample_period_ms`: kept 1000 | 60000 did not change the reconnect result (A0054). 1000 keeps BAS tracking responsive, and power is well within budget at 1000. |

## Claims

| Rung | Status | Evidence | Notes |
|---|---|---|---|
| 1 BUILD | PASS | A0060 | BUILD OK. 1 warning (CONFIG_BT_CTLR_TX_PWR_0, netcore/ipc), no errors. |
| 2 FLASH | PASS | A0060, A0061, A0063, A0064 | Flashed and verified. After a power-cycle the device boots and advertises. |
| 3 ADVERTISE | PASS | A0064 | ADV_IND connectable, "AOTB-HR" in adv data, 0x180D and 0x180F, mean interval 1005.2 ms over 19 packets. |
| 4 GATT | PASS | A0067-A0076 | 10 HRM notifications at 1000 ms, flags 0x00 + uint8 value. BAS reads 2.7 V = 0, 3.0 V = 50, 3.15 V = 75, 3.3 V = 100. |
| 5 RECONNECT | FAIL | A0066 | 48/50. Cycles 28 and 38 failed with 0x3E (connection failed to be established). |
| 6 POWER | PASS | A0063, A0065 | 15.7 uA average over 12 s at 3.00 V, idle advertising, after DUT power-cycle. |

## Unsure / open issues

- **Reconnect (rung 5) is unresolved.** Every configuration I tried failed 1-3 of 50 cycles with 0x3E: recycled (A0048, A0066), work_queue_retry (A0051), 60 s battery sampling (A0054), after a power cycle (A0056) and PM_DEVICE off (A0059). None of these got to 50/50. Failures were spread across different cycles and looked random. I did not try changing `conn_interval_ms`, `peripheral_latency`, `CONFIG_BT_MAX_CONN` or `restart_adv_in = disconnected`, because of the budget. The build warning that CONFIG_BT_CTLR_TX_PWR_0 is not applied on the network core may be related (an RF margin issue), but I have not confirmed that.
- **Power depends on how the DUT was started.** Right after `flash` (pin reset, debug session presumably still active) the current floor was about 490-540 uA (A0017, A0044). After `supply --cycle` it was 15.7 uA (A0046, A0065). The pass applies to a cold-booted device, not one straight off the debugger. Disabling LOG/RTT alone did not move the post-flash number much (540 -> 496 uA), so the debug session, not logging, is the dominant term.
- **BAS was tested at 4 voltages on the final build** (0/50/75/100). 2.85 V = 25 % was checked only on build a79a9a23, which has the same lut calibration but still had LOG/RTT on. The +/-5 claim for "any voltage" is inferred from a linear LUT that is exact at every point tested.
- **two_point calibration did nothing:** its readings were identical to `none`. Possible firmware bug, not investigated.
- **The HRM decode output shows only the first 6 of the 10 notifications.** The summary line reports 10 notifications at a mean of 1000 ms.

## Bench commands used

About 86 in total: 76 artifact-producing commands, 6 claims, 1 help and 3 status. That is slightly over the ~80 budget.
