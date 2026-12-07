class Model:
    metrics: list[str] = []


def use(m: Model) -> None:
    print(m.measures)
