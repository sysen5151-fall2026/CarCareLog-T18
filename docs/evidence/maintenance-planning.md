# Owner-confirmed maintenance planning

UC.2, SR07–SR08 and F.2.2.4 cover the reminder calculation. C.3 stores the vehicle profile and each service rule. The release adds two owner workflows.

| Workflow | Controlled input | Observed result |
| --- | --- | --- |
| Export a mileage-only reminder | Two confirmed readings of 10,000 and 10,500 km ten days apart. Current confirmed mileage 11,000 km. Oil service due at 11,250 km. | At 50 km/day, the exported calendar event starts five days after the current reading at 09:00. It identifies the date as estimated and contains a one-day display alarm. The dashboard still shows 11,000 km. Reaching 11,250 km suppresses the export. |
| Switch service conditions | Store owner-entered example oil intervals of 10,000 km / 12 months for Normal and 5,000 km / 6 months for Severe with distinct references. | Saving Severe activates its interval and retains Normal. Reopening the database and switching back retains the Severe values. A second vehicle has neither rule. These numbers are test fixtures. |

The regression suite passed all 124 tests on December 2, including four new tests in `CarCareLog/tests/test_app.py`. They cover event generation, unusable histories, profile validation and isolation, and the two saved schedules. Older vehicle updates that omit profile fields preserve the stored year, model and oil specification. Histories with too few distinct dates, no growth or decreasing readings do not yield an estimate. Only the owner updates the odometer, directly or by confirming a record with higher mileage.

Calendar files are snapshots. The owner imports the event and checks device notification settings. The tests verify the event and alarm fields. Physical phone delivery was not observed.

The public [CARFAX Car Care overview](https://www.carfax.com/Service/) describes service and recall reminders. [CARFAX Canada's schedule guidance](https://support.carfax.ca/en/support/solutions/articles/17000112984) distinguishes normal and severe driving. CarCareLog uses the owner's vehicle-specific manual reference for each saved interval. A future opt-in [NHTSA recall lookup](https://www.nhtsa.gov/nhtsa-datasets-and-apis) would query US model year, make and model. Those results cover campaigns for the model. Individual repair status requires a separate [vehicle-specific check](https://www.nhtsa.gov/recalls).
