class Base:
    size: int = 0

    def render(self, scale: int, *, label: str = "") -> str:
        return str(scale * self.size) + label


class Child(Base):
    def render(self, scale: int, *, label: str = "") -> str:
        return "child"


class Bag(dict[str, int]):
    pass


def build(size: int, *args: int, **kwargs: str) -> Base:
    base = Base()
    base.size = size + len(args) + len(kwargs)
    return base
