# Holdout discipline

- Rules are designed on the design period only (2016-07 to 2026-12).
- The final test is 2009-04 to 2015-06 (`data/early/`). It was downloaded after version 3 was
  committed (`895fe66`) and run once. Do not change a rule because of a final-test number.
- One exception was made and is disclosed everywhere the numbers appear: version 4 changed the
  stop to close-only after the final test exposed a flash-crash weakness. It was checked on
  design data and committed (`60343e3`) before the rerun. The rerun is a second look, not a test.
- 2023 to 2026 was the test period for versions 1 and 2. It was run three times, so it is now
  design data. Every test run is listed in the report.
- `tune.py` is a sensitivity table on the design period. It is not a search for better settings.
- The web simulator (`/api/simulate`) runs on the design period only, by design.
- Every setting tried is logged in the report. A bug fix found after a test run is
  allowed, but must be listed in the one-page write-up with the before and after numbers.
