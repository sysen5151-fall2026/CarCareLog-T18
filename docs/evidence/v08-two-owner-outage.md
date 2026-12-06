# V08: Two owner accounts during a shared receipt AI outage

**Result: Pass in local account mode, December 2, 2026.** Both owners could read their own existing history and manually confirm one new record while the configured receipt runtime was unreachable. Each owner's write left the other owner's complete dashboard and vehicle list unchanged. Both histories persisted after an application restart and fresh sign-ins.

The test used the product code at `5adb46b43312685f175ef3e08e74ea25ef225f8a`, the account-mode HTTP server and temporary SQLite ledgers. The [recorded run](v08-two-owner-outage.json) includes UTC timestamps, fixture rows, account-scoped reads and local backend file hashes. The [native V08 case](https://cloud.innoslate.com/cornell/p/746/database/entity/319974) covers [FCS.2.1.2, preserve core access during AI failure](https://cloud.innoslate.com/cornell/p/746/database/entity/289490).

| Observed point | Alder sedan, count / total | Birch wagon, count / total |
| --- | --- | --- |
| Baseline and after both initial draft failures | 1 / $20.00 | 1 / $35.00 |
| Alder confirms a $60.00 oil change | 2 / $80.00 | 1 / $35.00 |
| Birch confirms a $90.00 tire rotation | 2 / $80.00 | 2 / $125.00 |
| Repeat failed drafts, then restart and sign in again | 2 / $80.00 | 2 / $125.00 |

The two registered accounts each selected their own vehicle with local ID 1. A single non-listening TCP endpoint on loopback represented an unavailable model. The product's configured receipt adapter attempted a real connection. Both accounts used the same running application and endpoint across the two interleaved manual saves. Each account requested a receipt draft both before and after the saves. All four requests returned HTTP 503 with `runtime_unavailable` and an empty proposal. Both confirmed saves returned HTTP 201. At each checkpoint the test read both vehicle lists and histories through the signed-in sessions and checked stored fields and totals. It compared the peer's full dashboard and vehicle list before and after each save. The controlled outage window was 21:06:09.014 to 21:06:17.444 UTC.

This observation covers one injected outage, two local accounts, and synthetic service data. The [earlier selected-vehicle protocol](../verification/chapter14-protocol.md) and [November account demonstration](local-owner-demo-2026-11-23.md) preserve their original scopes. This new run combines the two conditions. Long-term availability and hosted access controls require separate evidence.

The full local regression suite, including this new case, passed all 125 tests in 55.746 seconds with zero skips on Windows, Python 3.14.8 and the pinned optional PDF reader, pypdf 6.21.4.

To reproduce from `CarCareLog/`, run:

```sh
python -m unittest discover -s tests -p test_owner_site.py -k test_v08_two_owners -v
```

Set `CARCARE_V08_EVIDENCE` to a new file path to capture another successful run. The test creates temporary account data and holds a non-listening loopback port throughout the outage. For this replay the receipt adapter has 0.5 seconds to connect to that port, and the owner client has 5 seconds to receive the application's response. This lets the test check the same HTTP 503, account isolation and ledger assertions whether the host refuses the connection immediately or lets the adapter time out.
