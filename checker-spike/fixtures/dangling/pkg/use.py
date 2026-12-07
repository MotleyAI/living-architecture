from pkg.model import Store


def make():
    return Store()


def annotated(s: Store) -> int:
    return s.fetch()


def constructed() -> int:
    return Store().fetch()


def inferred() -> int:
    return make().fetch()


def on_class() -> object:
    return Store.fetch


def bound(s: Store) -> object:
    method = s.fetch
    return method


def by_string(s: Store) -> object:
    return getattr(s, "fetch")
