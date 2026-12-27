# Holdout discipline

- Rules are designed on the development period only (2016-07 to 2022-12).
- `tune.py` is the only parameter search and reads development data only.
- The holdout (2023-01 onward) was run once, after the rules were committed (`e4c514b`).
  Its result is reported whatever it is. Do not change a rule because of a holdout number.
- The web simulator (`/api/simulate`) runs on development data only, by design.
- Every setting tried is logged in the report. A bug fix found after the holdout run is
  allowed, but must be listed in docs/ONE_PAGER.md with the before and after numbers.
