# Item 6: PyO3 module against sidecar

Data: `results/binding.json`, written by `py/binding_run.py`. The DEV-1607 map was recorded once under the ty core;
its largest export (1,523 files, 69 names, 79,222 facts asked, 1,538 texts opened before it) is asked of each core
through each binding, each run in a new process, median of 3. Each run opens the same texts, then times one `export`:

- `core`: inside the core (`core_seconds`, measured in Rust around `Core::call`);
- `handover`: the rest of the call. For the sidecar that is serialising the JSON, the pipe and `json.loads`. For PyO3
  it is building the Python objects;
- `convert`: the spike's conversion of that answer into trmv's `OccurrenceIndex` (pydantic, positions to offsets),
  the same code for both.

| | Export s | Core s | Handover s | Convert s | Answer MB | Peak MB: python / sidecar / total |
|---|---|---|---|---|---|---|
| ty, sidecar | 16.1 | 9.2 | 1.7 | 5.2 | 66.5 | 1,364 / 3,277 / 4,238 |
| ty, PyO3 | 14.5 | 9.3 | 0.9 | 4.3 | 66.5 | 4,056 / – / 4,056 |
| Pyrefly, sidecar | 13.4 | 6.8 | 1.5 | 5.0 | 63.9 | 1,332 / 5,750 / 6,573 |
| Pyrefly, PyO3 | 11.8 | 6.8 | 0.8 | 4.2 | 63.9 | 6,515 / – / 6,515 |
| basedpyright today (item 1, `share.json`) | 86.0 | 78.5 | 7.5 with the conversion | | 68.4 | checker 3,945 over the whole map |

- Neither binding changes the answer: the parity test (`tests/test_binding.py`) holds, and the occurrence and fact
  counts are equal per core.
- The checker's own state dominates memory either way. PyO3 saves the second copy of the answer: 180 MB on ty, 60 MB
  on Pyrefly.
- A raw split of the sidecar handover (scratch script, ty): first byte 0.7 s after the core finished, all bytes
  0.4 s later, `json.loads` 0.5 s.
- Two harness defects found and fixed while measuring: the sidecar client read its pipe unbuffered (one syscall per
  byte, 12 s on this answer), and the protocol conversion recomputed line starts for every position (185 s). Item 3's
  answers did not depend on either.
