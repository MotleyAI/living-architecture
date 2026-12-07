"""Item 6, PyO3 module against sidecar: time and peak memory of handing over the DEV-1607 export. Writes one JSON report; refuses a SLayer copy whose manifest hash differs.

Usage: binding_run.py [--slayer DIR] [--out FILE]
"""

from __future__ import annotations

import sys

from measure import runner_args


def main(argv: list[str] | None = None) -> int:
    runner_args(argv, __doc__)
    raise NotImplementedError("built with its item, after the cores")


if __name__ == "__main__":
    sys.exit(main())
