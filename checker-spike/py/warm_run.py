"""Item 11, warm mode: warm export and single-position latency after one-file edits, idle memory, many changed files. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: warm_run.py [--slayer DIR] [--out FILE]
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
