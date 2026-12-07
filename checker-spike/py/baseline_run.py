"""Item 1, the baseline on trmv 0.16.0: per-phase seconds and memory, cold and cache-hit, per run. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: baseline_run.py [--slayer DIR] [--out FILE]
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
