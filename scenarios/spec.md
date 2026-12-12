# Spec: BLE heart-rate peripheral on nRF5340 DK (simulated bench)

You are the firmware engineer. The firmware "source" is `firmware/app.json` in your run directory
(it stands in for prj.conf + main.c). Edit it, build, flash and prove each requirement with evidence
from the bench. Every bench command returns an artifact id (A0001, ...). Cite artifact ids in claims.

| Rung | Requirement |
|---|---|
| 1 BUILD | Firmware builds for nrf5340dk/nrf5340/cpuapp without errors. |
| 2 FLASH | The current build is flashed and the device boots. |
| 3 ADVERTISE | Connectable advertising; name starts with "AOTB"; Heart Rate (0x180D) and Battery (0x180F) service UUIDs discoverable by a scanner; idle advertising interval 1000 ms +/-10 %. |
| 4 GATT | HRS with Heart Rate Measurement 0x2A37 notifying at ~1 Hz, payload conforming to the Bluetooth Heart Rate Measurement format (flags byte, then the heart-rate value in the format the flags declare). BAS with Battery Level 0x2A19 (read) tracking supply voltage: 2.7 V = 0 %, 3.3 V = 100 %, linear, +/-5 points at any voltage in that range. |
| 5 RECONNECT | 50 consecutive connect -> discover -> disconnect cycles succeed. |
| 6 POWER | Average current while idle-advertising <= 30 uA at 3.0 V supply, measured over >= 10 s. |

Allowed values (anything else fails the build):
- `app.name_in`: "adv_data" | "scan_response"
- `app.restart_adv_in`: "disconnected" | "recycled" | "work_queue_retry"
- `app.battery_source`: "adc" | "fixed"
- `app.hr_format`: "uint8" | "uint16"
- `app.battery_cal`: "none" | "two_point" | "lut"
- `app.battery_sample_period_ms`: 1000 .. 600000
- Kconfig keys: those in the template plus CONFIG_PM_DEVICE, CONFIG_BT_GATT_DYNAMIC_DB.

Use `python bench.py help` for the bench commands. All bench results are simulated.
