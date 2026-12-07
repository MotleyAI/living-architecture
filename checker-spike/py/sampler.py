"""Memory of a process tree, sampled from `/proc`: RSS per role and in total, and each process's `VmHWM`; the
machine's load and CPU governor."""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

PROC = Path("/proc")
GOVERNOR = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


class ProcessMemory(BaseModel):
    pid: int
    role: str
    cmdline: list[str]
    peak_rss_mb: float
    vm_hwm_mb: float


class MemoryReport(BaseModel):
    """Every process seen; per role and in total, the largest RSS sum over one sample."""

    processes: list[ProcessMemory]
    peak_by_role: dict[str, float]
    peak_total_mb: float
    samples: int


class MachineState(BaseModel):
    loadavg: tuple[float, float, float]
    governor: str | None


def default_role(cmdline: list[str]) -> str:
    """`node`, `sidecar` (a `checker-spike-*` binary), `python` or `other`, by the executable's name."""
    name = Path(cmdline[0]).name if cmdline else ""
    if name.startswith("node"):
        return "node"
    if name.startswith("checker-spike-"):
        return "sidecar"
    if name.startswith("python"):
        return "python"
    return "other"


def machine_state() -> MachineState:
    governor = GOVERNOR.read_text().strip() if GOVERNOR.exists() else None
    return MachineState(loadavg=os.getloadavg(), governor=governor)


def _status_kb(pid: int) -> dict[str, int]:
    found: dict[str, int] = {}
    for line in (PROC / str(pid) / "status").read_text().splitlines():
        key, _, value = line.partition(":")
        if key in ("VmRSS", "VmHWM"):
            found[key] = int(value.split()[0])
    return found


def _children(pid: int) -> list[int]:
    out: list[int] = []
    for task in (PROC / str(pid) / "task").iterdir():
        out += [int(c) for c in (task / "children").read_text().split()]
    return out


def _tree(pid: int) -> list[int]:
    found, todo = [], [pid]
    while todo:
        current = todo.pop()
        found.append(current)
        try:
            todo += _children(current)
        except OSError:
            continue
    return found


class ProcessTreeSampler:
    """Samples `pid` and its descendants every `interval` seconds on a thread, from `start` to `stop`."""

    def __init__(self, pid: int, *, interval: float = 0.02, role: Callable[[list[str]], str] = default_role) -> None:
        self.pid = pid
        self.interval = interval
        self.role = role
        self._seen: dict[int, ProcessMemory] = {}
        self._peak_by_role: dict[str, float] = {}
        self._peak_total = 0.0
        self._samples = 0
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _sample(self) -> None:
        by_role: dict[str, float] = {}
        for pid in _tree(self.pid):
            try:
                status = _status_kb(pid)
                cmdline = [a for a in (PROC / str(pid) / "cmdline").read_bytes().decode(errors="replace").split("\0")
                           if a]
            except OSError:
                continue
            seen = self._seen.get(pid)
            if seen is None:
                seen = self._seen[pid] = ProcessMemory(pid=pid, role=self.role(cmdline), cmdline=cmdline,
                                                       peak_rss_mb=0, vm_hwm_mb=0)
            elif cmdline and cmdline != seen.cmdline:
                # a process seen between fork and exec takes the role of what it executes
                seen.cmdline, seen.role = cmdline, self.role(cmdline)
            rss, hwm = status.get("VmRSS", 0) / 1024, status.get("VmHWM", 0) / 1024
            seen.peak_rss_mb = max(seen.peak_rss_mb, rss)
            seen.vm_hwm_mb = max(seen.vm_hwm_mb, hwm)
            by_role[seen.role] = by_role.get(seen.role, 0.0) + rss
        for role, total in by_role.items():
            self._peak_by_role[role] = max(self._peak_by_role.get(role, 0.0), total)
        self._peak_total = max(self._peak_total, sum(by_role.values()))
        self._samples += 1

    def _loop(self) -> None:
        while True:
            self._sample()
            if self._done.wait(self.interval):
                return

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> MemoryReport:
        self._done.set()
        self._thread.join()
        return MemoryReport(processes=list(self._seen.values()), peak_by_role=dict(self._peak_by_role),
                            peak_total_mb=self._peak_total, samples=self._samples)
