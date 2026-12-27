# Coding style

- One job per module: `data` loads, `factors` scores, `engine` decides, `risk` limits,
  `backtest` simulates, `metrics`/`report` measure. No module reaches back up that chain.
- Every tunable number lives in `config.Config` with a comment giving the reason for its value.
  No magic numbers in logic, except scaling constants documented in the factor's docstring.
- Pure functions first. Risk rules take the account state and return a value or a reason;
  they do not read files or globals.
- Type hints on every function signature. Docstrings say *why*, in plain words a non-quant can read.
- No abstraction with a single user: no base classes, registries or plugin systems.
- `ruff check` and `ruff format` must pass (line length 100). `pytest` must pass.
- Mark a deliberate shortcut with a comment that names its limit.
