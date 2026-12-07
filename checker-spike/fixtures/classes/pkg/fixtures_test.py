import pytest


@pytest.fixture
def root_model() -> str:
    return "x"


def test_it(root_model: str) -> None:
    assert root_model == "x"
