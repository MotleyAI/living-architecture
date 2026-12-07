"""A sidecar that misbehaves as its first argument says, for the error tests.

Modes: exit-at-start, error-at-initialize, eof-after-initialize, crash-on-export, error-answer, malformed,
wrong-shape, misspelled, and log (answers like an empty core, appending each request to the file its second argument
names).
"""

import json
import sys

INFO = {"checker": "fake", "version": "0", "revision": "0"}


def answer(request: dict, **body: object) -> None:
    print(json.dumps({"id": request["id"], **body}), flush=True)


def main(mode: str, log: str | None = None) -> int:
    if mode == "exit-at-start":
        sys.stderr.write("boom at start\n")
        return 3
    for line in sys.stdin:
        request = json.loads(line)
        method = request["method"]
        if log is not None:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(request) + "\n")
        if method == "initialize":
            if mode == "error-at-initialize":
                answer(request, error={"message": "no workspace"})
            else:
                answer(request, result=INFO)
            if mode == "eof-after-initialize":
                return 0
        elif method == "shutdown":
            answer(request, result=None)
            return 0
        elif method in ("open", "change"):
            answer(request, result=None)
        elif mode == "crash-on-export" and method == "export":
            sys.stderr.write("thread 'main' panicked at core.rs\n")
            return 101
        elif mode == "error-answer":
            answer(request, error={"message": "bad request"})
        elif mode == "malformed":
            print("not json", flush=True)
        elif mode == "wrong-shape" and method == "export":
            answer(request, result=[])
        elif mode == "misspelled" and method == "export":
            at = {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 4}}
            occurrence = {"path": request["params"]["files"][0], "range": at, "name": "Nope", "kind": "name",
                          "declarations": [], "bindings": [], "receiver": None}
            answer(request, result={"occurrences": [occurrence], "answers": [], "followed": []})
        elif method == "export":
            answer(request, result={"occurrences": [], "answers": [], "followed": []})
        else:
            answer(request, result=[])
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
