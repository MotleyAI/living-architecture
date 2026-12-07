from typing import TypeVar


class Model:
    def __init__(self, columns: list[str]) -> None:
        self.columns = columns


T = TypeVar("T", bound=Model)


def c(kind: type[T]) -> T:
    return kind(**{"columns": []})
