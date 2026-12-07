class Model:
    metrics: list[str] = []


def get() -> Model | None:
    return None


def use() -> None:
    m = get()
    print(m.measures)
