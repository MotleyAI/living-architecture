"""A docstring moves every error down."""


class Model:
    measures: list[str] = []


def use(m: Model) -> None:
    print(m.missing)
