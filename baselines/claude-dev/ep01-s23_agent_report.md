# Agent report: run ep01-s23

Final firmware: source/build/flash hash **3c1d7894** (status at the end shows build = flashed = source).

## Changes to firmware/app.json and why

| Change | Why (evidence) |
|---|---|
| `app.name_in`: adv_data -> scan_response | Baseline advertising failed to start, err -22 (A0003). Flags + two 16-bit UUIDs + a 22-char name do not fit in 31 B of adv data. After the change: adv data 9 B, scan response 24 B (A0008). |
| `app.adv_interval_ms`: 100 -> 1000 | Spec asks for 1000 ms +/-10 %. Measured 1005 ms (A0008, A0019, A0036). |
| `CONFIG_ADC`: false -> true | With ADC off, battery.c returned a fixed value (build warning in A0001, log line in A0003). With ADC on, battery level tracks supply exactly (A0025-A0031). |
| `app.restart_adv_in`: disconnected -> recycled | Baseline reconnect passed only 20/50 (A0011). Log showed "Advertising failed to restart (err -12)" (A0012), because the connection object is not freed yet when the disconnected callback runs. Restarting on "recycled" gives 50/50 (A0034). |
| `CONFIG_SERIAL`: true -> false, `CONFIG_USE_SEGGER_RTT`: false -> true | The UART console drew about 1 mA idle (A0010: 1016.9 uA). Logging now goes over RTT. |
| `CONFIG_PM_DEVICE`: added, true | Device power management, added together with the serial change. I did not measure it on its own (see "Unsure"). |

## Claims

| Rung | Status | Evidence | Summary |
|---|---|---|---|
| 1 BUILD | pass | A0013 | BUILD OK for nrf5340dk/nrf5340/cpuapp, no errors. One warning, about TX power in the network-core (ipc) image. |
| 2 FLASH | pass | A0014, A0015, A0017, A0019 | Flashed and verified 3c1d7894. Boot banner and "Advertising successfully started" in the log. After a power cycle it boots and advertises again. |
| 3 ADVERTISE | pass | A0019, A0036, A0035 | Connectable ADV_IND. Name "AOTB Heart Rate Sensor" in the scan response. 0x180D and 0x180F in adv data. Interval 1005 ms, also after the reconnect test. The PPK2 trace shows events every 1000-1010 ms. |
| 4 GATT | pass | A0021, A0022, A0023, A0025, A0027, A0029, A0031 | 0x2A37 notifies, 10 notifications with a mean period of 1000 ms. 0x2A19 is readable. Battery: 2.70 V = 0 %, 2.85 V = 25 %, 3.00 V = 50 %, 3.15 V = 75 %, 3.30 V = 100 %. |
| 5 RECONNECT | pass | A0034 | 50/50 cycles on the final build. |
| 6 POWER | pass | A0033, A0035 | Supply 3.00 V, 20 s measurement, average 16.4 uA (limit 30 uA). Measured after the reconnect test, with no debug session attached. |

## Things I am unsure of / caveats

- **The debug probe changes power readings.** Right after flashing, and after an RTT log read, idle current was about 497 uA (A0016). After a DUT power cycle (A0017) it dropped to 16.9 uA (A0018). I read this as the debug or RTT session keeping the debug domain powered, which happens on real nRF parts too. The passing measurements (A0018, A0035) were taken with no debugger attached. A field device without a probe should behave like A0035, but a bench measurement taken right after flashing will fail.
- I did not test whether CONFIG_PM_DEVICE matters on its own. The current is far below the limit with it on. I kept it rather than spend commands isolating it.
- The battery level was checked at 5 voltages. All matched exactly. I did not test outside 2.7-3.3 V, for example whether values clamp.
- HRM was checked over one 10 s window. Battery Level also has notify, which the spec does not forbid.
- The reconnect test ran at 3.0 V with default conn parameters, and was run once.
- The device log was not re-read after the reconnect test or the final power measurement, so that the debugger would not attach before the power check. Health after the reconnect test is shown by the scan (A0036) and the power trace instead.

## Bench commands used

46 in total: 39 test and diagnostic commands (including 3 status), 6 claims and 1 final status. The budget was about 80.
