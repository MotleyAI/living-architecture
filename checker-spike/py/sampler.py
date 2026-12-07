"""Memory of a process tree, sampled from `/proc`: RSS per role and in total, and each process's `VmHWM`; the
machine's load and CPU governor."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel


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
    raise NotImplementedError


def machine_state() -> MachineState:
    raise NotImplementedError


class ProcessTreeSampler:
    """Samples `pid` and its descendants every `interval` seconds on a thread, from `start` to `stop`."""

    def __init__(self, pid: int, *, interval: float = 0.02, role: Callable[[list[str]], str] = default_role) -> None:
        raise NotImplementedError

    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> MemoryReport:
        raise NotImplementedError
