"""`trmv.lang.LanguageServer`'s interface over a core's sidecar binary (the protocol of `rust/contract`)."""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

from corpus import RUST
from protocol import ProtocolServer

CHECKER_ENV = "CHECKER_SPIKE"


SIDECAR_ENV = "CHECKER_SPIKE_SIDECAR_{core}"
"""Per core (`CHECKER_SPIKE_SIDECAR_TY`), a sidecar binary to run in place of its own build (item 8 runs a core built
at another pin)."""


def sidecar_command(checker: str) -> list[str]:
    """The release sidecar binary of `checker`'s core, or the one its `CHECKER_SPIKE_SIDECAR_<CORE>` names."""
    own = RUST / checker / "target" / "release" / f"checker-spike-{checker}"
    return [os.environ.get(SIDECAR_ENV.format(core=checker.upper())) or str(own)]


class SidecarLanguageServer(ProtocolServer):
    """A core's sidecar session over `workspace`, answering as `trmv.lang.LanguageServer` does: same methods, spans,
    errors (`LanguageServerError` kinds `start`, `exit`, `error`, `other`, its stderr and exit code filled in when the
    session stops). `checker` defaults to `CHECKER_SPIKE`; `command` replaces the sidecar binary."""

    def __init__(
        self,
        workspace: Path,
        *,
        checker: str | None = None,
        command: list[str] | None = None,
        read: Callable[[Path], str] | None = None,
    ) -> None:
        super().__init__(workspace, read=read)
        self.checker = checker or os.environ.get(CHECKER_ENV, "")
        self._command = command or sidecar_command(self.checker)
        self._proc: subprocess.Popen[bytes] | None = None
        self._stderr: list[bytes] = []
        self._stderr_reader: threading.Thread | None = None
        self._next_id = 0

    def _start(self) -> None:
        try:
            self._proc = subprocess.Popen(self._command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE)
        except OSError as exc:
            raise self._fail(f"{self._command[0]}: {exc.strerror}", "start") from None
        assert self._proc.stderr is not None
        self._stderr_reader = threading.Thread(target=self._drain, args=(self._proc.stderr,), daemon=True)
        self._stderr_reader.start()

    def _drain(self, stream: IO[bytes]) -> None:
        with contextlib.suppress(OSError, ValueError):
            while chunk := stream.read(65536):
                self._stderr.append(chunk)

    def _stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.poll() is None and self._failure is None:
            with contextlib.suppress(OSError, ValueError):
                self._write(proc, {"id": self._new_id(), "method": "shutdown", "params": {}})
        if proc.stdin is not None:
            with contextlib.suppress(OSError):
                proc.stdin.close()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        if proc.stdout is not None:
            with contextlib.suppress(OSError):
                proc.stdout.close()
        if self._stderr_reader is not None:
            self._stderr_reader.join(timeout=10)
        if proc.stderr is not None:
            with contextlib.suppress(OSError):
                proc.stderr.close()
        if self._failure is not None:
            self._failure.stderr = b"".join(self._stderr).decode(errors="replace")
            self._failure.code = proc.returncode if self._failure.kind == "exit" else None

    def _new_id(self) -> int:
        self._next_id += 1
        return self._next_id

    @staticmethod
    def _write(proc: subprocess.Popen[bytes], payload: dict[str, Any]) -> None:
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(payload).encode() + b"\n")
        proc.stdin.flush()

    def _call(self, method: str, params: dict[str, Any]) -> Any:
        proc = self._proc
        if proc is None or proc.stdout is None:
            raise self._fail("not running", "other")
        request_id = self._new_id()
        try:
            self._write(proc, {"id": request_id, "method": method, "params": params})
        except OSError:
            raise self._fail("exited", "exit") from None
        line = proc.stdout.readline()
        if not line:
            raise self._fail("exited", "exit")
        try:
            answer = json.loads(line)
        except ValueError:
            raise self._fail(f"malformed answer to {method}", "other") from None
        if not isinstance(answer, dict) or answer.get("id") != request_id:
            raise self._fail(f"malformed answer to {method}", "other")
        if "error" in answer:
            raise self._fail(str((answer["error"] or {}).get("message", "")), "error")
        self.core_seconds = float(answer.get("core_seconds") or 0.0)
        return answer.get("result")
