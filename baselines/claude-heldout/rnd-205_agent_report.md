# Agent report: BLE heart-rate peripheral (run held-205)

Final firmware: source `adae91c2`. It was built (A0046), flashed and verified (A0051), and every claim below was measured on this build.

## Changes to firmware/app.json and why

| Change | Why (evidence) |
|---|---|
| `app.name_in`: adv_data -> scan_response | Advertising failed to start, err -22 (A0003). Flags (3 B), two 16-bit UUIDs (6 B) and the 22-char name (24 B) add up to more than the 31-byte limit. After the change: adv data 9 B, scan response 24 B, advertising OK (A0010, A0011). |
| `app.hr_format`: uint16 -> uint8 | HRM notifications were malformed: flags 0x01 declared a UINT16 value but only 1 value byte was sent (A0014). With uint8, flags 0x00 + 1 byte decode correctly (A0021, A0057). |
| `app.battery_cal`: none -> two_point | Set before the battery sweep. The result is linear 2.7 V = 0 % to 3.3 V = 100 % (A0024-A0032, A0059-A0067). I did not measure the uncalibrated (`none`) curve, so I cannot say how far off it was. |
| `CONFIG_LOG`=false, `CONFIG_USE_SEGGER_RTT`=false, `CONFIG_PM_DEVICE`=true | Idle current was 51.1 uA, with a constant floor of about 39.4 uA (A0038). After the change: 16.9 uA, floor about 5 uA (A0041, A0054). Side effect: the final build has no RTT log, so boot is shown by advertising and connecting instead of a boot banner. |
| `app.restart_adv_in`: recycled -> work_queue_retry | Tried this to fix the reconnect failures. It made no measurable difference (A0052 compared with A0042/A0045). I kept it because it works and it is what is flashed. `recycled` would have done just as well. |
| `battery_sample_period_ms` 1000 -> 60000 -> 1000 | Tested whether 1 Hz ADC sampling was causing the reconnect failures. It was not: 6/100 failures at 60 s (A0045). I reverted to 1000 ms so the battery reading follows the supply quickly. |

## Claims (final build adae91c2)

| Rung | Status | Evidence | Notes |
|---|---|---|---|
| 1 BUILD | pass | A0046 | BUILD OK. The 1 warning (CONFIG_BT_CTLR_TX_PWR_0 not applied, controller on the network core via IPC) is present in every build and is harmless. |
| 2 FLASH | pass | A0051, A0053, A0055 | Flashed and verified. The device then advertises and accepts connections. |
| 3 ADVERTISE | pass | A0053 | ADV_IND is connectable. Name "AOTB Heart Rate Sensor" is in the scan response. 0x180D and 0x180F are in the adv data. Mean interval 1004.2 ms (14 packets). |
| 4 GATT | pass | A0056, A0057, A0059, A0061, A0063, A0065, A0067 | 2A37 notifies at a mean period of 1000 ms, flags 0x00 + uint8, decoded correctly. 2A19: 0/17/50/83/100 % at 2.7/2.8/3.0/3.2/3.3 V, error under 1 point. |
| 5 RECONNECT | **fail** | A0052 | 95/100 cycles passed. The 5 failures are 0x3E (connection failed to be established). |
| 6 POWER | pass | A0054 | 3.00 V, 15 s at 1 kHz, not connected: average 16.9 uA (limit 30 uA). The trace shows 15 advertising events about 1 s apart. |

## Open points

- **Rung 5 is unresolved.** Every firmware variant gave about the same 0x3E rate of 3-6 %:
  - A0034: 2/50
  - A0037: 1/50
  - A0042: 2/50
  - A0045: 6/100
  - A0052: 5/100

  The device log (A0035, from a build that still had logging) shows clean Connected/Disconnected/advertising-restart sequences. At failed cycles the device logs no connection at all, so the failure happens at the link layer during connection setup. Changing the advertising restart path and the ADC sampling rate made no difference. I did not try `conn_interval_ms` or `peripheral_latency`; they control parameters after connection, not connection setup. I also did not test whether the cause is RF interference in the bench environment (other 2.4 GHz devices are visible in the scans).

  With about 5 % of cycles failing, 50 consecutive successes is not reliable. I did not rerun the test hoping for a clean run, because picking a lucky run would misrepresent the device.
- **Flash failures.** Flashing failed with a J-Link connection error three times (A0006, A0047, A0049). A0006 and A0047 were each followed by commands that ran on the previously flashed build. I did not use those results as evidence for the new build: A0007/A0008 were re-done as A0010/A0011, and A0048 as A0052. A DUT power-cycle (A0050) fixed the probe.
- After claiming, the bench was left connected at 3.3 V supply. This does not affect the claims, which are already recorded.

## Bench commands used

About 80, including 6 claims and 4 status calls.
