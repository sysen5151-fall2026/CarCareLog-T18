# V07-SIM | Continuous dashboard sampling

**Supplementary analysis for SYSEN 5151 Team 18, SR14 (263265), V07 (319973).** Both sequences dispatch every logical slot. The test uses a disposable SQLite ledger on a local CarCareLog server. It neither changes the system clock nor uploads data.

## Accelerated simulation with a virtual clock

The scheduler advances the logical clock by one minute for each slot while the server and SQLite use their normal runtime. For every scheduled read, the scheduler logs its intent before the HTTP probe logs the actual request, response and measured duration. The verifier pairs these two records by slot, checks the ledger and recomputes coverage using the entire schedule. In the reference run, slot 84 has both records. Its result applies only to this simulation.

## Run and verify

Use Python 3.10 or later. From the folder containing this README, run the following.

```sh
python START_HERE.py
```

The script starts the application on loopback, runs both sequences, checks the new results and writes a fresh SIM_ directory. To verify only the archived example, use `python verify_sim.py run_01`. Use `python run_sim.py --short` for the two-hour sequence alone. A successful exit from the runner means all requested logical slots matched the fixture. If the system cannot start the service or a read fails, preserve the output and investigate.

The standalone bundle includes the required source subset. In a checkout, this directory belongs under `docs/verification/v07_sim/`. The scripts load project sources from the repository root when the packaged source folder is absent. They check the input files against the manifest. Use the pinned revision for reproduction if those files have changed.

## Reference results

The reference run used Linux, Python 3.12.14 and product snapshot 5e4bae02f2a13f1661d4510a40ace122bcd21a7a. Its combined elapsed time was 8.727 seconds. Startup readiness probes are outside both denominators.

| Accelerated schedule | Slots | Attempted | Qualified | Missing | Failed or late |
|---|---:|---:|---:|---:|---:|
| Two hours, both endpoints | 0–120 | 121 | 121 | 0 | 0 |
| Historical seven-day schedule | 0–10,079 | 10,080 | 10,080 | 0 | 0 |

Each probe used a real HTTP request to the single-owner dashboard. The logical schedule advances by 60 seconds per request without the intervening wait. Each request starts at the logical opening of its slot. Its measured duration must be below 60 seconds and the HTTP client uses a five-second socket timeout. Qualification requires HTTP 200, vehicle 1, three records for that vehicle and matching ledger and dashboard totals of 35,999 cents. The weekly comparison uses the project observer and its original 9,980-read threshold with the stricter ledger check.

The scheduler writes a heartbeat before each dispatch. Join each heartbeat CSV to the corresponding probes CSV by slot. The scheduler and probe use the same process. Heartbeats document dispatch intent and cannot independently establish that a machine stayed awake. The recorded UTC fields reflect actual execution. Only sim_offset_sec denotes logical time. The verifier also exercises the original two-hour checker with an in-memory virtual timeline. It does not create an official journal.

## Interpretation

These sequences check repeated retrieval and schedule accounting. No skipped probes or faults were injected. They cannot establish elapsed uptime, detect every sleep event, or recover an observation from a previous run. The December 5 observation remains Failed on coverage with 120 correct readings in 121 slots. The state of the service at minute 84 is unknown. Seven-day real-time availability remains unmeasured. The product and original acceptance criteria are unchanged.

The raw logs, results, checksum list and metadata reside in run_01. The runner and verifier were prepared and executed with OpenAI Codex. Independent team review should be recorded separately.
