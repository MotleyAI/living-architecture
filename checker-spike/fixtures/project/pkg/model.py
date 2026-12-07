class Model:
    def __init__(self) -> None:
        self.columns: list[str] = []


def typed(m: Model) -> list[str]:
    return m.columns


def untyped(m):  # pyright: ignore[reportMissingParameterType, reportUnknownParameterType]
    return m.columns  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
