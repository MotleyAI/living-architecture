"""Item 3, the resolution differential: recorded basedpyright sessions and command outputs replayed on each core, every difference classified. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: differential_run.py [--slayer DIR] [--out FILE]
"""

from __future__ import annotations

import sys

from measure import runner_args


def main(argv: list[str] | None = None) -> int:
    runner_args(argv, __doc__)
    raise NotImplementedError("built with its item, after the cores")


if __name__ == "__main__":
    sys.exit(main())
