# Local operator events (O7)

The operator runs CarCareLog in a terminal and watches standard error. Event lines start with a UTC timestamp, O7 and a fixed event code. They contain no vehicle or account identifiers, questions, service data, filenames, exception text or request URLs. Other startup tools can print their own messages. Share only the relevant O7 lines after inspection.

| Event | What the operator should check |
| --- | --- |
| service.ready | A local listener started. Use the dashboard to check the intended vehicle and latest confirmed entries. |
| service.error | An unexpected application request failed. Check service and database health before retrying. |
| ai.disabled, ai.busy, ai.receipt_failed | Check configuration, wait for the active request or offer manual entry. Check for an existing record before saving. |
| ai.lookup_failed | Search expansion failed. Rephrase the question and check local sources. A valid empty term list alone does not trigger this event. |
| backup.published, backup.failed | Verify snapshot age and available storage. Retain earlier good copies and check the next scheduled attempt. |
| recovery.restored, recovery.failed | Check the account, record count and totals after a restore. On failure, stop and inspect the authorized backup copies before further writes. |

## Trace and retest

The terminal implements local feedback to Ext.3 under [O7](https://cloud.innoslate.com/cornell/p/746/database/entity/245246), [SRD 1.2.7](https://cloud.innoslate.com/cornell/p/746/database/entity/263243) and [ASR 1.2.4](https://cloud.innoslate.com/cornell/p/746/database/entity/279110). See [event definitions](../../CarCareLog/backend/operator_events.py), [tests](../../CarCareLog/tests/test_operator_events.py) and [snapshot recovery](storage-recovery.md).

From CarCareLog/ run `python -m unittest discover -s tests -p test_operator_events.py -v`. The tests use temporary SQLite data and in-memory HTTP requests. Verify redaction, fallback, snapshot outcomes and behavior when the output stream is closed. The local implementation adds no remote alerting, stored incident feed or separate operator dashboard. These events provide no retrospective evidence for a missed observation in V07 or a human trial in V03.
