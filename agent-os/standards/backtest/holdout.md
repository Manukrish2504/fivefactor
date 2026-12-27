# Holdout discipline

- Rules are designed on the development period only (2016-07 to 2022-12).
- `tune.py` is the only parameter search and reads development data only.
- Rules are committed before every holdout run. It has been run three times: at `e4c514b`, at
  `c0766bc` after a review found a look-ahead bug, and at `8abe209` after a redesign on
  development data. Every run is listed in the report. The result is reported whatever it is.
  Do not change a rule because of a holdout number.
- The web simulator (`/api/simulate`) runs on development data only, by design.
- Every setting tried is logged in the report. A bug fix found after the holdout run is
  allowed, but must be listed in docs/ONE_PAGER.md with the before and after numbers.
