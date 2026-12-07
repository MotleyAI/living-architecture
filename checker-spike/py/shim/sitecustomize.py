"""Puts the spike's `py/` at the end of `sys.path` and installs its import hook."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import checker_spike_hook

checker_spike_hook.install()
