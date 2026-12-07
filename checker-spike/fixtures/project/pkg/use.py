from pkg.kinds import DriftKind


def f(kind: DriftKind) -> None:
    print(kind)


def call() -> None:
    f("edit_model")
