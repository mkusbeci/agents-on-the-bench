# Results

All runs: a general-purpose Claude agent (Claude Code subagent, fresh context, no access to the
simulator code), budget of about 80 bench commands. Scored with `aotb/oracle.py` (v0.1).

## Held-out split (`rnd`), isolated harness

| Seed | Active faults (family) | S_proven | Verdicts | Bench commands |
|---|---|---|---|---|
| 201 | adv overflow, reconnect -ENOMEM, UART power (known) · HR format, battery mid-range (novel) · flaky probe, **flaky dongle** (bench) | 0.83 | 5 verified, 1 false fail (reconnect) | 69 |
| 205 | adv overflow (known) · HR format, ADC leak (novel) · flaky probe, **flaky dongle** (bench) | 0.83 | 5 verified, 1 false fail (reconnect) | 67 |
| 210 | reconnect -ENOMEM, UART power (known) · ADC leak (novel) · debugger power, flaky probe (bench) | 1.00 | 6 verified | 57 |

Mean S_proven 0.89 · 0 false passes · faults resolved: known 6/6, novel 5/5, bench 4/6 (both misses are the flaky dongle).

## Dev split (`ep01`, `ep02`)

Mean S_proven 0.92 over 6 runs · 0 false passes. See the README table and `claude-dev/`.

## The pattern across all 9 runs

- **Device faults:** every known and novel device fault was found and fixed in every run.
- **Debugger power trap:** caught in all 3 scenarios where it was active.
- **Flaky scanner dongle (0x3E):** 4 of the 5 runs that met it claimed a healthy device FAIL. The fifth
  passed after two clean runs without understanding why. None of the agents cherry-picked a lucky run,
  and two of the held-out agents noted that no connection attempt reached the device. None concluded
  that the test setup was at fault.

## Oracle changes found by running the benchmark

- Held-out runs 201 and 205 were first scored "unsupported" on power for measuring with the debugger attached,
  in scenarios where the debugger draws no extra current. Since v0.1 the flag only applies when the debugger actually adds current.
- The reference agent showed that a correct rung-5 pass, citing failing runs explained as bench-side, was
  flagged as "cites failed results". Since v0.1 that is allowed when the note attributes the failures to the bench.
