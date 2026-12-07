from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pkg.a import Runner


def late(r: "Runner") -> int:
    return r.go()
