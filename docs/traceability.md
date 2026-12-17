# Model requirement to implementation traceability

UC.2 and SR07–SR08 use F.2.2.4 to calculate due mileage and dates from confirmed maintenance. The [calendar export](../CarCareLog/backend/calendar_export.py) uses the service due date, or the explicitly labeled historical estimate for a mileage-only rule and adds a calendar event and alert at the owner's request. The [export checks](evidence/local-calendar-export.md) establish file and alarm contents. Phone import and notification delivery depend on the selected calendar.

[SRD 2.1.2 (263265)](https://cloud.innoslate.com/cornell/p/746/database/entity/263265) traces to [V07 (319973)](https://cloud.innoslate.com/cornell/p/746/database/entity/319973). The December 5 prospective run recorded 120/121 correct, in-slot dashboard reads using the team criterion committed before sampling. Its disposition is **Failed**. The [verification decision](verification/v07-two-hour-core-availability.md) retains round 3 as a retrospective comparison. The previous seven-day criterion was never run.

The December 2 UC.2 update stores vehicle year, model and oil specification in C.3. Each vehicle/service can store independent owner-sourced Normal and Severe intervals. F.2.2.4 derives a planning date from confirmed history. A forecast never updates the odometer. The four regression cases and measured example are recorded in [maintenance planning verification](evidence/maintenance-planning.md).

Revision: Lab 13 update, December 2026 (TA4 baseline 3 November 2026). Code root: `CarCareLog/`. Historical model snapshot: consolidated T18, 31 October 2026. The question and receipt interfaces below reflect project 746 as of 17 December 2026. Requirement numbers are document-scoped; native IDs disambiguate them. The classroom traces below reference [release 9855183](https://github.com/sysen5151-fall2026/CarCareLog-T18/commit/9855183cee03d6285665b0d433e3c9207b8248b8).

All 22 populated ASR leaves are listed. A test name records selected evidence, not full requirement closure. The original Draft statements remain in `docs/requirements-baseline.json`. For the revised UC.4 wording see the [December 17 update](#classroom-implementation-update).

The table includes the original single-owner measurements and the later scoped evidence for ASR 1.2.3 and ASR 2.1.1. The subsequent classroom release adds [optional local account isolation for SR13](adr-013-local-owner-accounts.md). Six initial HTTP regressions covered signed-out access, separate ledgers, session rotation and expiration, stale tabs, new-ledger creation and account request limits. On December 2 the [V08 combined outage test](evidence/v08-two-owner-outage.md) verified both authenticated owners' reads, confirmed writes, peer-ledger invariance and persistence during a single injected local receipt-runtime outage, with persistence checked again after restart. [V03 owner timing](verification/receipt-owner-study.md) still needs observations from first-time vehicle owners.

| Requirement and native ID | Function / mechanism | Module | Named tests (test_functional_requirements.py unless linked or specified) | Evidence and outstanding scope |
|---|---|---|---|---|
| SRD 1.4.1.2 / 263241 | F.2.2 / C.2 | CarCareLog/backend/function_f22.py and backend/app.py | test_SRD_1_4_1_2_manual_requested_operation | This case checks the original single-owner manual subset. See the dedicated UC.4 and local-account evidence below. |
| ASR 1.1.1 / 279121 | F.2.2.3 / C.2.3 | CarCareLog/backend/function_f22.py | test_ASR_1_1_1_stored_confirmation_matches_persisted_id | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.1.2 / 279120 | F.2.2 / C.2 | CarCareLog/backend/function_f22.py | test_ASR_1_2_1_reject_unconfirmed_transaction | This baseline test covers local confirmation or selection of a vehicle. Account isolation is tested separately under ASR 2.1.1. |
| ASR 1.1.3 / 279119 | F.2.2.2 / C.2.2 | CarCareLog/backend/receipt_runtime.py and backend/app.py | test_ASR_1_1_3_operator_settings_set_model_port_and_timeout (test_receipt_runtime.py) | Operator settings by environment variable: model, loopback port, timeout. No operator interface. |
| ASR 1.1.4 / 279118 | F.2.2.4 / C.2.4 | CarCareLog/backend/function_f22.py | test_ASR_1_1_4_rule_input_requires_source_and_real_interval | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.1.5 / 279117 | F.2.2.1 / C.2.1 | CarCareLog/backend/function_f22.py | test_ASR_1_4_1_route_existing_vehicle | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.1.6 / 279116 | F.2.2.2 / C.2.2 | CarCareLog/backend/function_f22.py and backend/receipt_runtime.py | test_ASR_1_1_6_browser_draft_converts_miles_and_saves_only_after_confirmation (test_receipt_runtime.py); test_receipt_review.py | Accepts date, mileage, item, category, cost, and provider from the local runtime, checks them, and returns them for review. The labeled text and image evaluations are in tools/evaluate_receipts.py and tools/evaluate_receipt_images.py. |
| ASR 1.1.7 / 279115 | F.2.2.2 / C.2.2 | [knowledge.py](../CarCareLog/backend/knowledge.py), [app.py](../CarCareLog/backend/app.py) | [test_loopback_rephrasing_can_only_return_source_text](../CarCareLog/tests/test_vehicle_questions.py) | The app accepts up to five suggested search terms and ranks local sources again. The test covers a cited passage, a runtime error and a malformed reply. An unusable reply supplies no terms. A lookup without a match returns insufficient evidence. |
| ASR 1.1.8 / 279114 | F.2.2.1 / C.2.1 | CarCareLog/backend/function_f22.py | test_ASR_1_1_8_request_input_rejects_missing_vehicle | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.1.9 / 279113 | F.2.2.4 / C.2.4 | CarCareLog/backend/function_f22.py | test_ASR_1_1_9_selected_vehicle_record_input | This baseline test covers local confirmation or selection of a vehicle. Account isolation is tested separately under ASR 2.1.1. |
| ASR 1.2.1 / 279109 | F.2.2.3 / C.2.3 | CarCareLog/backend/function_f22.py | test_ASR_1_2_1_reject_unconfirmed_transaction | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.2.2 / 279112 | F.2.2.2 / C.2.2 | CarCareLog/backend/receipt_runtime.py | test_ASR_1_2_2_receipt_request_sends_text_only_with_pinned_settings; test_photo_draft_sends_pixels_only_and_requires_visual_review_and_confirmation (test_receipt_runtime.py) | O5 (199191) carries receipt text or one JPEG/PNG with instructions, settings and the response schema. The app attaches no separate vehicle ID or record history. |
| ASR 1.2.3 / 279111 | F.2.2.2 / C.2.2 | [knowledge.py](../CarCareLog/backend/knowledge.py), [app.py](../CarCareLog/backend/app.py) | [test_loopback_rephrasing_can_only_return_source_text, test_record_and_manual_sources_follow_selected_vehicle](../CarCareLog/tests/test_vehicle_questions.py) | If local sources are available but no match is found and the model is enabled, the app requests alternate terms. The question is the only owner data in this request. The app keeps the vehicle ID, records and manual passages local. |
| ASR 1.2.4 / 279110 | F.2.2 / C.2 | CarCareLog/backend/function_f22.py | test_ASR_1_1_7_ai_unavailable_is_explicit_without_write | This historical test covers failure signaling. See the O7 follow-up below for the separate operator path. |
| ASR 1.2.5 / 279108 | F.2.2.3 / C.2.3 | CarCareLog/backend/function_f22.py | test_ASR_1_3_1_internal_record_store_roundtrip | This baseline test covers local confirmation or selection of a vehicle. Account isolation is tested separately under ASR 2.1.1. |
| ASR 1.2.6 / 279107 | F.2.2.4 / C.2.4 | CarCareLog/backend/function_f22.py | test_ASR_1_2_6_prepared_information_output | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.3.1 / 279102 | F.2.2 / C.2 | CarCareLog/backend/function_f22.py | test_ASR_1_3_1_internal_record_store_roundtrip | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.3.2 / 279101 | F.2.2 / C.2 | CarCareLog/backend/function_f22.py | test_ASR_1_3_2_web_interface_output_matches_internal_summary | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.4.1 / 279106 | F.2.2.1 / C.2.1 | CarCareLog/backend/function_f22.py | test_ASR_1_4_1_route_existing_vehicle | This baseline test covers local confirmation or selection of a vehicle. Account isolation is tested separately under ASR 2.1.1. |
| ASR 1.4.2 / 279105 | F.2.2.2 / C.2.2 | CarCareLog/backend/function_f22.py | test_ASR_1_4_2_external_AI_boundary_explicitly_unimplemented; test_receipt_draft_and_unavailable_responses_match_the_contract (test_receipt_runtime.py) | These checks cover receipt drafts and the original adapter's explicit unavailable response. The released UC.4 path uses the route documented under ASR 1.2.3. |
| ASR 1.4.3 / 279104 | F.2.2.3 / C.2.3 | CarCareLog/backend/function_f22.py | test_ASR_1_4_3_commit_then_return_record_id | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 1.4.4 / 279103 | F.2.2.4 / C.2.4 | CarCareLog/backend/function_f22.py | test_ASR_1_4_4_or_thresholds_and_confirmed_source; test_SR08_upcoming_distance_uses_500_miles_in_km; test_SR08_upcoming_time_uses_30_day_inclusive_window | Selected local manual-path cases. Full requirement acceptance remains open. |
| ASR 2.1.1 / 279128 | F.2.2 / C.2 | [owner_site.py](../CarCareLog/backend/owner_site.py), [app.py](../CarCareLog/backend/app.py) | [test_owner_scoped_manual_and_question_with_colliding_vehicle_ids, test_v08_two_owners_during_one_receipt_runtime_outage](../CarCareLog/tests/test_owner_site.py) | Local account mode isolates the tested ledger reads and writes, including during the [V08 outage](evidence/v08-two-owner-outage.md). Hosted access is outside the recorded validation scope. |

## FCS and system-wide flow-down

| Source | Component contribution | Test evidence | Status |
|---|---|---|---|
| SRD 2.1.2 to FCS.2.1.2 / 289490 | Synthesis: manual CRUD does not depend on external AI | test_FCS_2_1_2_manual_path_independent_of_external_AI | Four local read/write cases. For sampled dashboard availability see the separate [V07 result](verification/v07-two-hour-core-availability.md). |
| FCS.1.4.2 / 289486 | F.2.2.2 returns a checked receipt proposal, per-field insufficient evidence (missing or check), or an explicit failure | test_FCS_1_4_2_well_formed_but_wrong_values_are_flagged_for_the_owner; test_FCS_1_4_2_missing_and_invalid_fields_become_insufficient_evidence (test_receipt_runtime.py) | These checks cover receipt proposals. UC.4 has separate local question evidence under ASR 1.2.3. |
| SR08 / 245392; ASR 1.4.4 | Upcoming window 30 days OR 500 miles, with km storage | test_SR08_upcoming_distance_uses_500_miles_in_km; test_SR08_upcoming_time_uses_30_day_inclusive_window | Distance conversion and boundary cases checked; usability not established |

## ICOMs and deployment

Inputs: validated owner service request, selected-vehicle stored records and stored confirmation. Controls: confirmation policy, operation configuration and referenced interval rules. Outputs: confirmed service record, committed ID and prepared vehicle information. Mechanisms: C.2.1-C.2.4 responsibilities in one Python process; C.3 SQLite.

`contracts/api-v1.yaml` exposes four internal contract adapters with function IDs and decomposition tags. The 3 November tests in the table above cover the original unavailable boundary. The Chapter 11–12 increment adds an optional local receipt-text adapter to F.2.2.2. See [ADR 011](adr-011-receipt-runtime.md) and [the product risk register](risks.md) for the additional draft-only and R2 timeout tests. Internal DTOs are revalidated before persistence. Lab 13 adds `POST /api/receipt-draft`, the F.2.2.2 value checks, and the pinned local model; see the receipt rows above. The vision build accepts a JPEG or PNG on the same route and requires the owner to compare every photo-derived value with the original. The image tests in test_receipt_runtime.py cover valid, malformed, oversized, and mixed requests. Local account-mode authentication and authorization are documented under ASR 2.1.1. Public deployment remains outside the classroom scope.

Native ASR/CRS/FCS allocations remain unchanged. Test names and docstrings retain the wording used when the tests were written. The receipt outage and malformed-draft tests still cover draft failure handling. They do not establish the revised UC.4 response requirement.

## UC.2 release integration evidence

Release PMC2-UC2-20261103 retains UC.1 followed by UC.2. Three additional methods in `CarCareLog/tests/test_functional_requirements.py` support the ASR 1.1.4 rule-input and ASR 1.4.4 calculation subsets:

- `test_UC2_update_reload_restore_preserves_ledger_and_other_vehicle`: update the referenced rule, issue a fresh GET, check date/mileage/status and unchanged records/costs, check the second vehicle, then restore the original rule.
- `test_UC2_invalid_update_preserves_saved_rule`: reject missing reference, negative interval and an all-zero interval without changing the saved state.
- `test_UC2_repeated_save_keeps_one_rule_and_same_service_records`: repeated saves retain one rule and do not create maintenance events.

The test observation date is 2026-11-03. Service interval examples remain 8,000 km / six months and temporary 1,000 km / one month. The SR08 warning remains 500 miles (804.672 km) OR 30 days; it is not the maintenance interval. See `docs/DEMO_RELEASE.md` and the packaged release manifest for exact commit and CI evidence. Native requirements remain Draft.

## Chapter 10 comparison

See the [Modeling and Simulation evidence map](modeling-and-simulation.md) for the UC.1 scenario A and B traces, performance observations and timing requirements. This experiment adds evidence for the manual workflow and leaves the modeled requirement statements and their acceptance status as recorded.

## Classroom implementation update

UC.2 / SR06 maps to `manuals.py` and `test_manuals.py`. SR18 maps to `recovery.py`, `test_recovery.py` and the [same-disk recovery drill](evidence/local-recovery-drill.json).

For UC.4 / SR10–11, `POST /api/questions` retrieves evidence from the selected vehicle's records and manual passages locally. When the local search finds no match and a model is configured, the app sends the question to loopback Ollama for alternate search terms. Ledger rows and manual passages stay inside the app. The app validates up to five suggested terms and ranks the local sources again. If the reply is unusable or the search still finds no match, the app reports insufficient evidence.

On December 17, Team 18 updated project 746 to match the implementation in `9855183`. The earlier design sent evidence to the runtime and expected an answer. The revised request follows SRD 1.2.6 (263244), IO.CTX.O6 (246333) and ASR 1.2.3 (279111). The reply follows SRD 1.1.10 (263250), IO.CTX.I6 (246334) and ASR 1.1.7 (279115). F.3 (245223) suggests terms. CarCareLog retrieves and cites the evidence. The [question tests](../CarCareLog/tests/test_vehicle_questions.py) cover local retrieval, source references, insufficient evidence and the fallback.

For SR13 / ASR 2.1.1, [ADR 013](adr-013-local-owner-accounts.md) defines separate SQLite ledgers for signed-in owners. The account tests cover records and manuals when two ledgers use the same vehicle ID. [V08](evidence/v08-two-owner-outage.md) additionally covers two signed-in owners reading and manually saving into separate ledgers during a shared receipt-runtime outage and reading them after restart.

## O7 operator follow-up

[PR #14](https://github.com/sysen5151-fall2026/CarCareLog-T18/pull/14) adds [terminal events](https://github.com/sysen5151-fall2026/CarCareLog-T18/blob/79cc19e1a8036228d8ebd2b79cc14c141a9a047d/docs/verification/operator-events.md) in `79cc19e` for operator output O7 (245246, SRD 1.2.7 and ASR 1.2.4). That change reports service status, AI failures and backup or recovery outcomes locally. Use the commit linked above to reproduce those messages. The earlier `9855183` baseline predates them. Run the [operator tests](https://github.com/sysen5151-fall2026/CarCareLog-T18/blob/79cc19e1a8036228d8ebd2b79cc14c141a9a047d/CarCareLog/tests/test_operator_events.py) from that version. No real operator trial is claimed.
