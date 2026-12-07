from typing import Literal


def take(k: Literal["formula", "sql"]) -> str:
    return k


class K:
    FORMULA = "formula"


v = take(K.FORMULA)
