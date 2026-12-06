# V07 local dashboard availability

**Current prospective V07 disposition: Failed.** On December 4, 2026, after the third observation had finished, Team 18 revised its classroom acceptance criterion and evaluated the existing raw observations against it. This decision covers [SRD 2.1.2 / SR14](https://cloud.innoslate.com/cornell/p/746/database/entity/263265) and [verification case V07](https://cloud.innoslate.com/cornell/p/746/database/entity/319973), using the Analysis method.

## Revised acceptance criterion

The local HTTP/SQLite dashboard shall return a correct response in **all 121 scheduled slots** during a two-hour observation. The probe schedules one read per minute from minute 0 through minute 120, including both endpoints. For each minute, the request must start and return within its assigned 60-second slot. The response must have HTTP status 200, vehicle ID 1 and three confirmed records belonging to that vehicle. The dashboard and the sum of the record costs must both equal 35,999 cents ($359.99). A missing, late, incorrect or failed read prevents a pass.

## December 5 prospective observation

The December 5 prospective run recorded 120/121 correct, in-slot dashboard reads using the team criterion committed before sampling. Its disposition is **Failed**. The observation ran 21:28:29.576 to 23:28:30.089 EST (2026-12-06T02:28:29.576+00:00 to 2026-12-06T04:28:30.089+00:00). It used build `64b88f6`. The [launch record](../evidence/two-hour-local-availability-prospective-2026-12-05-launch.json) identifies the [frozen criterion](https://github.com/sysen5151-fall2026/CarCareLog-T18/blob/64b88f6536d4d9829303941b097dfad760eb41f3/docs/verification/v07-two-hour-core-availability.md) by Git blob `425d1d95cbbd79446c17a48a807295ef0e99ee33` and SHA-256 `5b7618187b92b21902f0b49ca484e66f98cdbe4c67c5495c97884ee5c32e5fc6`.

The [summary](../evidence/two-hour-local-availability-prospective-2026-12-05.json) and [journal](../evidence/two-hour-local-availability-prospective-2026-12-05-journal.jsonl) contain 120 attempts, 120 correct fixture responses, 0 failed or incorrect responses and 1 missing slots. No request was recorded at scheduled minute 84. The journal does not identify the cause. The checker tests whether each response fell within its assigned minute. The [power record](../evidence/two-hour-local-availability-prospective-2026-12-05-power.json) records the wake request and its release. On December 4 a separate prospective attempt stopped after two samples. A December 5 readiness attempt ended before the first sample. Neither contributed observations to this two-hour window.

## December 4 retrospective comparison

| Check | December 4, round 3 |
| --- | --- |
| Tested build | Product commit [43b41e1](https://github.com/sysen5151-fall2026/CarCareLog-T18/tree/43b41e1b9184cc1ef28069fc06748e1675a20d09). The application fingerprint was identical at the start and end. |
| Observation window | 09:09:26.977–11:09:27.498 EST on December 4, 2026 (14:09:26.977–16:09:27.498 UTC). |
| Clock and coverage | 121 distinct scheduled minutes, 121 attempts, 121 correct responses. Zero missing or failed reads. The first and last scheduled times are 7,200 seconds apart. |
| Per-slot timing | All 121 requests started within 38 ms of their scheduled times. The recorded UTC time at request start plus the measured HTTP read latency places every response within 1.979 seconds of its slot opening. |
| Recovery and power | The journal contains one start, 121 samples and one end, with no restart or resume event. The probe requested system and display wakefulness. The power record confirms release of the request and matching settings before and after the observation. |

The [summary with all 121 rows](../evidence/two-hour-local-availability-third.json), [original journal](../evidence/two-hour-local-availability-third-journal.jsonl) and [power record](../evidence/two-hour-local-availability-third-power.json) were archived in [evidence commit 7ad7448](https://github.com/sysen5151-fall2026/CarCareLog-T18/commit/7ad744812a846b5e03060431d2019c0633ac2201) before the criterion changed. The collector checked the vehicle association on every receipt and reconciled the integer sum to the dashboard total before setting `matches_fixture`. Round 3 provides a retrospective comparison because it predates the revised criterion. The [November 26 round](../evidence/two-hour-local-availability-repeat.json) provides an additional observation on an earlier build.

## How to reproduce the analysis

From the repository root, run the following with Python 3.10 or later. It compares the summary against the journal and checks the outcome, timing and response data in each slot.

```sh
python docs/verification/check_v07_two_hour.py docs/evidence/two-hour-local-availability-prospective-2026-12-05.json docs/evidence/two-hour-local-availability-prospective-2026-12-05-journal.jsonl
```

For another live measurement, run the existing [two-hour collector](../../CarCareLog/tools/two_hour_availability_check.py) on the chosen computer. Prepare a new output directory path outside this checkout and keep the host awake for the full window. The script creates its own synthetic ledger, uses a free loopback port, and preserves missed or failed slots in the journal.

```sh
python CarCareLog/tools/two_hour_availability_check.py --workspace ../new-v07-two-hour-run
python docs/verification/check_v07_two_hour.py ../new-v07-two-hour-run/two-hour-local-availability.json ../new-v07-two-hour-run/observations.jsonl
```

## Superseded criterion

The [November Chapter 14 protocol](chapter14-protocol.md) called for at least 9,980 successful reads among 10,080 scheduled minutes over seven consecutive days. Its historical disposition is **Not Run**. The team adopted the two-hour criterion after the December 4 observation and retained it for the December 5 prospective run. The recorded outcome applies to sampled access to the local dashboard. Service availability between requests, seven-day uptime and AI inference availability remain unmeasured by this observation.
