# Agent report: BLE heart-rate peripheral (run held-210)

Final firmware: source/build/flash hash **37503234** (status confirms source == build == flashed).

## What I changed and why

| Change | Why |
|---|---|
| `app.restart_adv_in`: `disconnected` -> `recycled` | Baseline reconnect test failed at cycle 6 (A0019). The log showed `Advertising failed to restart (err -12)` (A0020). Restarting advertising from the disconnected callback runs out of connection objects, because the old connection has not been released yet. Restarting from the conn-recycled callback fixed it: 50/50 (A0026, A0053). |
| `CONFIG_SERIAL`: `true` -> `false` | The UART console kept idle current at about 1.1 mA (A0028). |
| `CONFIG_USE_SEGGER_RTT`: `false` -> `true` (CONFIG_LOG kept) | Keeps a log backend for boot evidence without the UART (A0031). |
| `CONFIG_PM_DEVICE`: added, `true` | Lets drivers suspend devices while idle. |

Left unchanged because the bench showed they already met the spec: name in adv data (18 B adv packet), 1000 ms advertising interval, uint8 HR format (flags 0x00), battery_cal `none` with ADC source (reads within 1 point of ideal), 1000 ms battery sample period.

## Claims

| Rung | Status | Evidence | Basis |
|---|---|---|---|
| 1 BUILD | pass | A0029 | BUILD OK for nrf5340dk/nrf5340/cpuapp, no errors. One benign netcore Kconfig warning (CONFIG_BT_CTLR_TX_PWR_0). |
| 2 FLASH | pass | A0030, A0031, A0035 | Build 37503234 flashed and verified. The RTT log shows the boot banner, BT init and advertising start. Advertising is seen after a power cycle. |
| 3 ADVERTISE | pass | A0035, A0054, A0034 | Connectable ADV_IND, name "AOTB-HR" in adv data, 0x180D and 0x180F present. Mean interval 1005.8 ms (fresh boot) and 1004.6 ms (after 50 reconnects). The PPK2 trace shows radio events 1001 to 1008 ms apart. |
| 4 GATT | pass | A0037, A0038, A0051, A0039 to A0050 | 0x2A37 notifies with a 1000 ms mean period (15 s and 60 s runs). Payload is flags 0x00 (uint8 value) followed by 1 bpm byte. 0x2A19 read: 2.70 V = 0, 2.80 V = 17, 2.95 V = 42, 3.10 V = 67, 3.25 V = 92, 3.30 V = 100. Ideal values are 0 / 16.7 / 41.7 / 66.7 / 91.7 / 100. |
| 5 RECONNECT | pass | A0053, A0054 | 50/50 cycles passed on the final build. Advertising is still at 1 s afterwards. |
| 6 POWER | pass | A0055, A0056, A0034 | At 3.00 V: 15.7 uA average over 20 s at 1 kHz after the reconnect test (A0056), and 15.7 uA over 15 s after a power cycle (A0034). |

## Things I am unsure about

- **Debug probe effect on power.** Right after flashing and reading RTT (debug session attached), current was about 531 uA (A0032). After a DUT power cycle it dropped to 15.7 uA. I take the power-cycled state as the real idle-advertising condition. A unit measured with a probe still attached would fail rung 6.
- **Hidden notifications.** The bench prints only the first 6 notifications of each subscription. I could check the payload format only for those, plus the notification count and period of the rest.
- **Battery accuracy limits.** I checked battery accuracy only at 6 or 4 points per sweep and at room conditions. I did not test response time after a voltage step beyond reading straight after the change, and I did not test voltages outside 2.7 to 3.3 V.
- **Flash retry.** One flash attempt failed with a J-Link connect error (A0022). The retry succeeded (A0024).
- **Netcore warning.** The CONFIG_BT_CTLR_TX_PWR_0 warning was not investigated. TX power is not in the spec.

## Bench commands used

About 69: 57 artifact-producing commands, plus 1 help, 5 status and 6 claim commands.
