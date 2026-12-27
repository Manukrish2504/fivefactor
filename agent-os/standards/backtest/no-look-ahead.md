# No look-ahead

- A value on day D may use only what was known at the NSE close of day D.
- Series published after the NSE close are lagged in `data.py` before use
  (USD/INR and Brent: 1 day; Wikipedia pageviews: 2 days).
- Decisions made at the close of D are filled at the open of D+1, never at D's close.
- A rebuilt open price may use only the previous day's close (`data.clean_bars`).
- Rolling statistics use trailing windows only. No centred windows, no full-sample scaling.
- `tests/test_core.py::test_factors_do_not_look_ahead` must keep passing: deleting future
  rows must not change any past factor value. So must `test_open_price_uses_nothing_from_later_that_day`.
