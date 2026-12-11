"""Measurement: the process-tree sampler reports RSS per role and in total and each process's `VmHWM` on a
synthetic tree; the machine state; every runner refuses a SLayer copy whose manifest hash differs."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

import baseline_run
import binding_run
import differential_run
import gate_run
import pytest
import warm_run
from corpus import ManifestMismatch
from sampler import ProcessTreeSampler, default_role, machine_state

MB = 1 << 20
CHILD = """
import sys, time
from pathlib import Path
held = b"x" * ({mb} * {MB})
Path(sys.argv[1]).touch()
while not Path(sys.argv[2]).exists():
    time.sleep(0.01)
"""
PARENT = """
import subprocess, sys, time
from pathlib import Path
held = b"x" * ({mb} * {MB})
child = subprocess.Popen([sys.executable, "-c", {child!r}, sys.argv[1], sys.argv[2], "role=child"])
child.wait()
"""


def _role(cmdline: list[str]) -> str:
    return next((a.removeprefix("role=") for a in cmdline if a.startswith("role=")), "other")


def test_the_sampler_reports_each_role_the_total_and_each_high_water_mark(tmp_path: Path) -> None:
    ready, done = tmp_path / "ready", tmp_path / "done"
    child = CHILD.format(mb=120, MB=MB)
    proc = subprocess.Popen([sys.executable, "-c", PARENT.format(mb=60, MB=MB, child=child), str(ready), str(done),
                             "role=parent"])
    try:
        sampler = ProcessTreeSampler(proc.pid, interval=0.01, role=_role)
        sampler.start()
        deadline = time.monotonic() + 30
        while not ready.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(0.3)
        done.touch()
        proc.wait(timeout=30)
        report = sampler.stop()
    finally:
        done.touch()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    roles = {p.role: p for p in report.processes}
    assert set(roles) == {"parent", "child"}
    assert roles["parent"].pid == proc.pid
    assert roles["parent"].vm_hwm_mb >= 60
    assert roles["child"].vm_hwm_mb >= 120
    assert report.peak_by_role["parent"] >= 60
    assert report.peak_by_role["child"] >= 120
    assert report.peak_total_mb >= 180
    assert report.peak_total_mb <= sum(report.peak_by_role.values())
    assert report.samples > 0


@pytest.mark.parametrize(("cmdline", "role"), [
    (["/opt/node/bin/node", "langserver.index.js", "--stdio"], "node"),
    (["/x/rust/ty/target/release/checker-spike-ty"], "sidecar"),
    (["/usr/bin/python3.14", "-m", "trmv"], "python"),
    (["/repo/python/.venv/bin/python", "trmv-refactor"], "python"),
    (["/usr/bin/git", "status"], "other"),
])
def test_default_roles(cmdline: list[str], role: str) -> None:
    assert default_role(cmdline) == role


def test_machine_state_has_load_and_governor() -> None:
    state = machine_state()
    assert all(v >= 0 for v in state.loadavg)
    governor = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
    assert state.governor == (governor.read_text().strip() if governor.exists() else None)


@pytest.mark.parametrize("runner", [baseline_run, differential_run, gate_run, binding_run, warm_run],
                         ids=lambda m: m.__name__)
def test_every_runner_refuses_a_slayer_copy_with_another_manifest(runner: ModuleType, tmp_path: Path) -> None:
    copy = tmp_path / "slayer"
    (copy / "slayer").mkdir(parents=True)
    (copy / "slayer" / "__init__.py").write_text("", encoding="utf-8")
    out = tmp_path / "report.json"
    argv = ["--slayer", str(copy), "--out", str(out)]
    with pytest.raises(ManifestMismatch):
        runner.main(argv)
    assert not out.exists()
