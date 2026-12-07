from typing import Any

import pkg.models as models
from pkg import Base
from pkg.models import Child as Kid


def typed(b: Base) -> str:
    return b.render(2, label="x")


def untyped(b):
    return b.render(3)


def anything(b: Any) -> str:
    return b.render(4)


def forward(b: "Base") -> int:
    return b.size


def calls() -> str:
    kid = Kid()
    return kid.render(scale=1) + models.build(1, 2, x="y").render(5)
