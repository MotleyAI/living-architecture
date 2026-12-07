import functools


def kwonly(*, model_name: str) -> str:
    return model_name


bound = functools.partial(kwonly, model_name="x")
