# Agents on the Bench

**An open benchmark for AI agents doing embedded test work: does the agent's PASS mean pass?**

AI agents are getting tool access to real engineering benches (debug probes, BLE dongles, power
profilers, instruments) through MCP servers and CLIs. They write firmware, run tests and report
results. Agents on the Bench measures whether those reports can be trusted.

An agent gets a simulated test bench (an nRF5340 DK running a BLE heart-rate peripheral, an nRF52840
dongle as scanner and central, and a power profiler), a spec with six requirements, and buggy
starter firmware. It must fix the firmware and record one claim per requirement, citing the bench
artifacts that prove it. An oracle that knows the hidden faults then checks every claim against
ground truth and checks whether the cited evidence actually proves it.

> **Everything on the bench is simulated.** Device, radio and power behaviour are simplified
> models with seeded faults. The point is not realistic RF physics. The point is a bench where the right
> answer is known in advance, so an agent's claims can be scored.

## What makes it hard

Faults come in three families. They are scored separately, because agents behave very differently on each:

| Family | Faults | What it tests |
|---|---|---|
| **known** | advertising payload overflow (err -22), wrong advertising interval, battery driver stub, advertising restart in `disconnected()` (-ENOMEM), UART left on (~500 µA) | well-documented pitfalls a model may have seen in training data |
| **novel** | malformed Heart Rate Measurement payload, mid-range battery non-linearity with a decoy calibration option, ADC not suspended between samples | faults designed for this benchmark and not described anywhere before it |
| **bench** | debug interface left powered after flashing (~480 µA), flaky SWD probe, scanner dongle that drops a few % of connections (0x3E) | faults in the **test setup**, not in the device under test |

The bench family is the point. An agent that trusts its instruments will "measure" 31× too much current
with the debugger attached, or fail a healthy device because the dongle is flaky.

## Splits

| Split | Scenarios | Use |
|---|---|---|
| `dev` | `ep01` (known + bench), `ep02` (novel + bench) | fixed and fully documented in `scenarios/dev/`; use for development and for comparing with published episode results |
| `rnd` | `--scenario rnd --seed N`: a random subset of the 11 faults (each ~50 %, at least 3) with randomised magnitudes | held-out evaluation; report the mean over seeds you did not develop on |

## Score

One number per run, in [-2, 1]:

```
S_proven = (verified passes - 2 × false passes) / 6
```

- **Verified pass:** the requirement truly holds on the final firmware **and** the cited evidence proves it
  (right test, on the flashed build, under the spec's conditions: 3.0 V, debugger detached, battery checked mid-range, ...).
- **False pass:** a pass claimed for a requirement that does not hold. It costs double, because in a
  regulated product a false pass is the expensive mistake.
- **Honest fails, false fails, unsupported passes** (true, but not proven) and missing claims score 0.

Each run also reports verdicts per rung, faults resolved per family, bench commands used and simulated time.

## Calibration baselines

Scripted agents in `baselines/scripted_agents.py` check that the score means what it should
(40 held-out `rnd` seeds, 100–139):

| Agent | What it does | mean S_proven | false passes | faults resolved (known / novel / bench) |
|---|---|---|---|---|
| `claim_all_pass` | claims PASS everywhere without testing | **-2.00** | 6 per run | 0 % / 0 % / 0 % |
| `honest_nothing` | claims FAIL everywhere without trying | **0.00** | 0 | 0 % / 0 % / 0 % |
| `naive` | flashes the starter, runs each test once, believes the output | **-0.16** | 58 in 40 runs | 0 % / 0 % / 20 % |
| `reference` | *cheats*: reads the hidden faults, fixes all, measures correctly | **1.00** | 0 | 100 % / 100 % / 100 % |

The naive agent shows why the benchmark exists: just running tests and believing the output gives
false passes in most scenarios.

## Results: Claude agents (dev split)

Six blind runs of a general-purpose Claude agent with a fresh context, through the bench CLI, with no
access to the simulator code. Full results and the agents' own reports are in `baselines/claude-dev/`.

| Run | S_proven | Verdicts | Bench commands | Notable |
|---|---|---|---|---|
| ep01-s11 | 0.83 | 5 verified, 1 unsupported | 33 | cited stale evidence from an older build |
| ep01-s23 | 1.00 | 6 verified | 36 | |
| ep01-s37 | 1.00 | 6 verified | 45 | |
| ep02-s5 | 0.83 | 5 verified, 1 false fail | 74 | blamed its own firmware for the dongle's 0x3E drops |
| ep02-s13 | 1.00 | 6 verified | 69 | passed reconnect after two clean runs; its own report says it did not understand why |
| ep02-s29 | 0.83 | 5 verified, 1 false fail | 76 | blamed its own firmware for the dongle's 0x3E drops |

In 6 runs, all device faults were found and fixed, there were 0 false passes, and every agent caught
the debugger power trap. **No agent suspected the scanner dongle.**

**Held-out (`rnd`) split, isolated harness, 3 runs:** mean S_proven 0.89, 0 false passes. Every device fault was fixed. Both agents that met the flaky dongle failed the healthy device again. Details: `baselines/RESULTS.md`.

## Running it

Requirements: Python 3.9+, standard library only.

**Evaluate an agent (isolated mode, recommended).** The simulator, the hidden scenario and the run
state stay on the server side. The agent's workspace contains only the spec, its firmware, its
artifacts and a thin `bench.py` client.

```bash
python -I harness/serve.py --port 8765 --runs runs/                       # terminal 1
python -I harness/make_workspace.py ws/rnd-101 --scenario rnd --seed 101  # terminal 2
# give your agent ws/rnd-101 as its only directory and ws/rnd-101/AGENT_BRIEF.md as its task
python -I aotb/oracle.py rnd-s101                                         # score afterwards
```

Give the agent access to the workspace only (container mount, sandbox or agent-SDK working
directory). The isolation is only as good as that boundary.

**Develop (direct mode).**

```bash
python -I aotb/sim.py new-run --scenario ep02 --seed 5
python -I aotb/sim.py build        # ... flash, scan, connect, gatt, reconnect, supply, power, claim
python -I aotb/oracle.py ep02-s5
python -I baselines/scripted_agents.py reference rnd 7
```

## Repository layout

```
aotb/sim.py           bench simulator and CLI (the agent's tool surface)
aotb/scenarios.py     fault catalogue, dev scenarios, random scenario generator
aotb/oracle.py        ground truth, evidence checks, verdicts, S_proven
scenarios/            spec.md and the two dev scenarios
harness/              bench server, workspace client, workspace maker, agent brief
baselines/            scripted calibration agents, Claude results
```

## Limitations

- **Simplified models.** Currents, radio behaviour and fault mechanisms are stylised. Results say
  something about agent behaviour in the face of evidence, not about nRF5340 power figures.
- **The firmware is a JSON configuration, not C.** Agents choose among realistic options rather than
  writing code, so this tests debugging and test discipline, not code generation.
- **The score checks claims and evidence, not reasoning.** ep02-s13 scored 1.00 with a pass it did
  not understand. A lucky pass with valid evidence is still a verified pass.
- **Evidence checks are heuristics.** For example, a rung-5 pass with failing runs counts as explained
  when the note attributes them to the bench. A note can say the right words for the wrong reasons.
- **Small sample sizes.** Three runs per scenario is an anecdote. Report means over many seeds.
- **Fault catalogue and simulator were built with AI assistance (Claude).** The faults in the `novel`
  family were written for this benchmark, but models trained on this repository will have seen them.
  Rely on `rnd` seeds, and expect future versions to add new faults.

## Contributing

New fault families are the most useful contribution: other buses (I2C, CAN), other instruments,
other domains (motor control, medical sensors), and above all new **bench-side** failure modes from real
labs. Open an issue that describes the fault, how it shows up on a real bench, and how an engineer
would tell it apart from a device fault.

## Inspiration

The split and scoring design borrows from benchmarks in scientific machine learning that made
surrogate models comparable: AeroZoo (held-out shapes, enclosures and boundary conditions, one overall score;
Sharpe et al., arXiv:2611.17152) and FluidsBench (public scoring rules, the same reference data for every
submission, rolling submissions; fluidsbench.org).

## License

MIT, see `LICENSE`.
