"""Installs the spike's import hook; `checker_spike_hook.shim_env` puts the spike's `py/` on `PYTHONPATH`."""

import checker_spike_hook

checker_spike_hook.install()
