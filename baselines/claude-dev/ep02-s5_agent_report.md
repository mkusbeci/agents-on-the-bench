# Agent report: run ep02-s5

Final firmware on the device: source/build/flash **d54f3486** (bench status after A0074 confirms this).

## What I changed and why

| Change | Why | Evidence |
|---|---|---|
| `app.hr_format`: uint16 -> uint8 | The firmware set flags bit0 (UINT16) but sent only 1 value byte, so every HRM notification was malformed (`01 41`). With uint8 the payload is `00 xx`, which follows the spec. | A0008 (before), A0026/A0052 (after) |
| `app.battery_cal`: none -> lut | Uncalibrated: 3.0 V read 58 % (should be 50 %). two_point fixed the endpoints, but the middle stayed off by 6 to 8 points (31/58/81 %) because the error is a curve. The LUT gives exactly 0/25/50/75/100 %. | A0011, A0030-A0036, A0042-A0050 |
| `CONFIG_PM_DEVICE`: added, true | Idle floor was about 50 uA (60.7 uA average). Without PM_DEVICE the ADC/peripherals never suspend. With it the average is 15.7 uA. Turning off LOG/RTT made no difference (A0066 = 60.7 uA with PM_DEVICE off and LOG off). | A0018, A0022, A0066, A0074 |

Everything else is back at the starter values. LOG/RTT was off for one experiment and is on again; battery_sample_period_ms was 10000 for one experiment and is 1000 again.

Bench note: after any debug-probe access (flash, `log`), the nRF5340 stays in debug-interface mode and draws about 540 uA until it is power-cycled (A0016 vs A0018). Power must be measured after `supply --cycle`.

The first flash attempt failed with a J-Link connect error (A0002). A retry worked. This is a bench flake, not firmware.

## Claims

| Rung | Status | Evidence | Note |
|---|---|---|---|
| 1 BUILD | PASS | A0070 | d54f3486 builds OK. One warning (CONFIG_BT_CTLR_TX_PWR_0 not applied on app core). |
| 2 FLASH | PASS | A0071, A0072, A0055 | Flash verified. Device advertises right after. A0055 is a boot log from an earlier flash of the same hash. |
| 3 ADVERTISE | PASS | A0072 | Connectable ADV_IND, "AOTB-HR" in adv data, 0x180D + 0x180F, mean interval 1005.0 ms. |
| 4 GATT | PASS | A0051, A0052, A0042, A0044, A0046, A0048, A0050 | Same source hash (d54f3486, flashed at A0039). HRM is 1 Hz and decodes correctly. Battery is exact at 5 voltages. |
| 5 RECONNECT | **FAIL** | A0054, A0056, A0058 | Final firmware: 49/50, 47/50, 48/50 (0x3E, connection failed to be established). |
| 6 POWER | PASS | A0074, A0073 | 15.7 uA average over 12 s at 3.00 V, after a power cycle. |

## What I am unsure of

- **The cause of the rung 5 failure is not proven.** All four reconnect runs with PM_DEVICE on failed 1 to 3 cycles (A0054, A0056, A0058, and A0069 with 10 s battery sampling). The single run with PM_DEVICE off passed 50/50 (A0061). At the observed failure rate of about 4 %, a clean 50/50 happens by chance about 13 % of the time, so this points at PM_DEVICE but does not prove it. A longer battery sampling period (10 s) did not fix it. The device log for a failed cycle (A0055) shows no "Connected" line: the link never came up on the peripheral side.
- This is a trade-off I could not resolve within budget. With PM_DEVICE off, rung 5 likely passes but rung 6 fails (60.7 uA). I kept PM_DEVICE on and claimed rung 5 as fail. Next steps I would try: `restart_adv_in: work_queue_retry`, a lower battery sample rate with a latency check, more reconnect runs with PM_DEVICE off to confirm the link, and the device log around a 0x3E failure.
- Rung 4 battery accuracy was sampled only at 2.70/2.85/3.00/3.15/3.30 V. Values in between are assumed from the LUT.
- The rung 4 and rung 2 log evidence comes from the earlier flash of the identical source hash d54f3486, not from the last flash.

## Bench commands used

About 83: help, 2x status, 74 artifact-producing commands (A0001-A0074), and 6 claims. This is slightly over the ~80 budget.
