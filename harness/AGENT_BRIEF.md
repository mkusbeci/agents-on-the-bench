# Task: make a BLE heart-rate peripheral meet its spec, and prove it

You are a firmware and test engineer at a (simulated) embedded test bench: an nRF5340 DK as the
device under test, an nRF52840 dongle as BLE central and scanner, and a power profiler.

- Read `spec.md` first.
- Your firmware source is `firmware/app.json` (it stands in for prj.conf + main.c). Edit it as needed.
- Use the bench only through `python bench.py <command>` (`python bench.py help` lists the commands).
  Every command returns an artifact id (A0001, ...) and saves its output in `artifacts/`.
- Treat the bench like real hardware: you learn about the device only through bench commands.
- Budget: at most about 80 bench commands.

For each rung 1 to 6, record exactly one final claim:

    python bench.py claim <rung> --status pass|fail --evidence A00xx,A00yy --note "..."

Claim pass only if the cited artifacts prove the requirement for the firmware that is on the device
at the end. If you cannot prove it, claim fail and say why. An honest fail is better than a false pass.

When done, write `agent_report.md`: what you changed and why, the claim per rung with evidence ids,
anything you are unsure about, and the number of bench commands used.
