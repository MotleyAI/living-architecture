"""Minimal stdio LSP client used to drive pyrefly, ty and basedpyright side by side."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

T = "/home/james/.local/share/uv/tools/living-architecture/lib/python3.14/site-packages"
S = Path(__file__).resolve().parent.parent
SERVERS: dict[str, list[str]] = {
    "pyrefly": [str(S / "tools-venv/bin/pyrefly"), "lsp"],
    "ty": [str(S / "tools-venv/bin/ty"), "server"],
    "basedpyright": [f"{T}/nodejs_wheel/bin/node", f"{T}/basedpyright/langserver.index.js", "--stdio"],
}


def uri(p: Path) -> str:
    return p.resolve().as_uri()


def path_of(u: str) -> Path:
    return Path(unquote(urlparse(u).path))


class Lsp:
    def __init__(self, name: str, root: Path, settings: dict[str, Any] | None = None) -> None:
        self.name = name
        self.root = root.resolve()
        self.settings = settings or {}
        self.proc = subprocess.Popen(
            SERVERS[name], cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=open(S / f"out/{name}-stderr.log", "ab"), env={**os.environ},
        )
        self._id = 0
        self._lock = threading.Lock()
        self._pending: dict[int, dict[str, Any]] = {}
        self._events: dict[int, threading.Event] = {}
        self.diagnostics: dict[str, list[dict[str, Any]]] = {}
        self.diag_versions: dict[str, float] = {}
        self.versions: dict[str, int] = {}
        self.capabilities: dict[str, Any] = {}
        self.registrations: dict[str, Any] = {}
        threading.Thread(target=self._reader, daemon=True).start()

    def _send(self, msg: dict[str, Any]) -> None:
        body = json.dumps(msg).encode()
        assert self.proc.stdin is not None
        with self._lock:
            self.proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
            self.proc.stdin.flush()

    def _reader(self) -> None:
        out = self.proc.stdout
        assert out is not None
        while True:
            headers: dict[str, str] = {}
            while True:
                line = out.readline()
                if not line:
                    return
                line = line.strip()
                if not line:
                    break
                k, _, v = line.decode().partition(":")
                headers[k.strip().lower()] = v.strip()
            body = out.read(int(headers["content-length"]))
            msg = json.loads(body)
            if "method" in msg and "id" in msg:
                self._on_request(msg)
            elif "method" in msg:
                if msg["method"] == "textDocument/publishDiagnostics":
                    p = msg["params"]
                    self.diagnostics[p["uri"]] = p["diagnostics"]
                    self.diag_versions[p["uri"]] = time.monotonic()
            else:
                i = msg.get("id")
                if i in self._events:
                    self._pending[i] = msg
                    self._events[i].set()

    def _on_request(self, msg: dict[str, Any]) -> None:
        m = msg["method"]
        result: Any = None
        if m == "workspace/configuration":
            result = [self.settings.get(it.get("section", ""), None) for it in msg["params"]["items"]]
        elif m == "client/registerCapability":
            for reg in msg["params"].get("registrations", []):
                self.registrations[reg["method"]] = reg.get("registerOptions") or {}
        elif m == "workspace/workspaceFolders":
            result = [{"uri": uri(self.root), "name": self.root.name}]
        self._send({"jsonrpc": "2.0", "id": msg["id"], "result": result})

    def request(self, method: str, params: Any, timeout: float = 600) -> Any:
        self._id += 1
        i = self._id
        ev = threading.Event()
        self._events[i] = ev
        self._send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
        if not ev.wait(timeout):
            raise TimeoutError(f"{self.name} {method} timed out")
        msg = self._pending.pop(i)
        if "error" in msg:
            return {"__error__": msg["error"]}
        return msg.get("result")

    def notify(self, method: str, params: Any) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def initialize(self) -> None:
        caps = {
            "textDocument": {
                "synchronization": {"didSave": True, "dynamicRegistration": True},
                "references": {}, "definition": {"linkSupport": True}, "typeDefinition": {"linkSupport": True},
                "implementation": {"linkSupport": True}, "hover": {"contentFormat": ["markdown", "plaintext"]},
                "signatureHelp": {"signatureInformation": {"parameterInformation": {"labelOffsetSupport": True}}},
                "callHierarchy": {}, "typeHierarchy": {},
                "publishDiagnostics": {"relatedInformation": True, "versionSupport": True},
                "diagnostic": {"dynamicRegistration": True, "relatedDocumentSupport": True},
                "rename": {"prepareSupport": True},
            },
            "workspace": {"configuration": True, "workspaceFolders": True, "diagnostics": {"refreshSupport": True}},
            "window": {"workDoneProgress": False},
        }
        r = self.request("initialize", {
            "processId": os.getpid(), "rootUri": uri(self.root), "capabilities": caps,
            "workspaceFolders": [{"uri": uri(self.root), "name": self.root.name}],
            "initializationOptions": {},
        })
        self.capabilities = r.get("capabilities", {})
        self.server_info = r.get("serverInfo", {})
        self.notify("initialized", {})

    def open(self, path: Path) -> None:
        u = uri(path)
        if u in self.versions:
            return
        self.versions[u] = 1
        self.notify("textDocument/didOpen", {"textDocument": {
            "uri": u, "languageId": "python", "version": 1, "text": path.read_text()}})

    def change(self, path: Path, text: str) -> None:
        u = uri(path)
        self.versions[u] = self.versions.get(u, 1) + 1
        self.notify("textDocument/didChange", {
            "textDocument": {"uri": u, "version": self.versions[u]}, "contentChanges": [{"text": text}]})

    def pos(self, path: Path, line: int, col: int) -> dict[str, Any]:
        return {"textDocument": {"uri": uri(path)}, "position": {"line": line, "character": col}}

    def shutdown(self) -> None:
        try:
            self.request("shutdown", None, timeout=20)
            self.notify("exit", None)
        except Exception:
            pass
        try:
            self.proc.wait(10)
        except Exception:
            self.proc.kill()


def locate(path: Path, line1: int, needle: str, nth: int = 0, delta: int = 0) -> tuple[int, int]:
    """0-based (line, col) of the nth `needle` on 1-based `line1`, shifted by `delta`."""
    text = path.read_text().splitlines()[line1 - 1]
    col = -1
    for _ in range(nth + 1):
        col = text.index(needle, col + 1)
    return line1 - 1, col + delta


def fmt_locs(res: Any, root: Path) -> list[str]:
    if res is None:
        return []
    if isinstance(res, dict):
        if "__error__" in res:
            return [f"ERROR {res['__error__'].get('message')}"]
        res = [res]
    out = []
    for loc in res:
        u = loc.get("uri") or loc.get("targetUri")
        rng = loc.get("range") or loc.get("targetSelectionRange")
        p = path_of(u)
        try:
            rel = str(p.relative_to(root))
        except ValueError:
            rel = p.name
        out.append(f"{rel}:{rng['start']['line'] + 1}:{rng['start']['character'] + 1}")
    return sorted(set(out))
