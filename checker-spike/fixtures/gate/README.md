Item 4's gate cases. Each case is one module, `mod.py`, before and after an edit. `py/gate_run.py` writes each
checker's own baseline on `before.py`, checks `after.py` against it, and reports whether the edit's error shows.
`shifted` has no new error: it must stay hidden when the baselined one moves down.
