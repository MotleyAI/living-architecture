from typing import Literal, Protocol, TypedDict, override

from pydantic import BaseModel

Mode = Literal["fast", "slow"]


class Base:
    """A renderable base; see `Base.render`."""

    def render(self, scale: int) -> str:
        return str(scale)


class Marked(Base):
    @override
    def render(self, scale: int) -> str:
        return "marked" + super().render(scale)


class Unmarked(Base):
    def render(self, scale: int) -> str:  # implicit override of Base.render
        return "unmarked"


class Renderable(Protocol):
    def render(self, scale: int) -> str: ...


class Structural:
    def render(self, scale: int) -> str:
        return "structural"


class Unrelated:
    def render(self) -> None:
        return None


class Config(BaseModel):
    model_name: str
    mode: Mode = "fast"


class Opts(TypedDict):
    scale: int


class Widget:
    pass


LegacyWidget = Widget
