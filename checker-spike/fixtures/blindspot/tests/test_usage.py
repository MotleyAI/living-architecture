from unittest import mock
from unittest.mock import patch

from pkg import Base, LegacyWidget, typed
from pkg.models import Marked


def test_typed() -> None:
    assert typed(Marked()) == "marked2"


def test_patch_func() -> None:
    with patch("pkg.usage.typed", autospec=True) as m:
        m.return_value = "x"


def test_patch_member() -> None:
    with mock.patch.object(Base, "render", autospec=True) as m:
        m.return_value = "y"
        assert Base().render(1) == "y"


def test_alias() -> None:
    assert LegacyWidget() is not None
