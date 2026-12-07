class Model:
    measures: list[str] = []


def use(m: Model) -> None:
    print(m.measures)
