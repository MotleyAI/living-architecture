from typing import Any

from pkg.models import Base, Config, Mode, Opts, Renderable


def untyped(x):  # untyped receiver
    return x.render(1)


def anyrecv(x: Any) -> str:
    return x.render(1)


def typed(b: Base) -> str:
    return b.render(scale=2)


def proto(r: Renderable) -> str:
    return r.render(2)


def strings(b: Base) -> bool:
    fn = getattr(b, "render")
    setattr(b, "render", fn)
    return hasattr(b, "render")


def fields(c: Config) -> object:
    return Config.model_fields["model_name"], c.model_name


def literal(m: Mode) -> bool:
    return m == "fast"


def carrier(b: Base, **kw: int) -> str:
    return b.render(**kw)


def keyed() -> str:
    opts: Opts = {"scale": 3}
    d = {"scale": 4}
    return carrier(Base(), **opts) + carrier(Base(), scale=d["scale"])


def caller() -> str:
    return typed(Base()) + proto(Base())
