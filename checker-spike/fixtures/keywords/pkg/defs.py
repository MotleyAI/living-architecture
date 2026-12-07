from dataclasses import dataclass
from typing import overload


@dataclass
class Base:
    field: int


@dataclass
class Model(Base):
    name: str


class Plain:
    def __init__(self, size: int, *, tag: str) -> None:
        self.size = size


class Sub(Plain):
    pass


def spread(alpha: int, **kw: int) -> int:
    return alpha


@overload
def pick(x: int, *, mode: str) -> int: ...
@overload
def pick(x: str, *, kind: str) -> str: ...
def pick(x: int | str, *, mode: str = "", kind: str = "") -> int | str:
    return x


class Called:
    def __call__(self, *, depth: int) -> int:
        return depth
