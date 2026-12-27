# Money and risk

- Paper money only, denominated in Dumroo Coins (DC). Nothing in this repo may place a real order.
- Every fill pays `cost_per_side`. The stop fires on a close below it and sells at the next
  open (`stop_on_close`): a stop is a trigger, not a guaranteed price.
- Position size is the smaller of what the score asks for (`engine.target_exposure`) and
  `risk.exposure_cap`; it never exceeds `max_exposure` (no borrowing).
- Limits are checked every day at the close in this order: max total loss, drawdown breaker,
  monthly loss limit. A limit always overrides the factor score.
- Monthly locks latch: once the loss limit is hit (or the target, when `lock_after_target` is on),
  it stays in force until the next month.
- Every decision and every trade carries a written reason.
- User input from the web UI is validated in `config.with_overrides` and nowhere else.
